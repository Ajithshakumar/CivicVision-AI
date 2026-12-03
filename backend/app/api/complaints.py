from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from PIL import Image
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, joinedload

from app.ai.detector import CATEGORY_TO_DEPARTMENT_CODE, DetectionBox, get_civic_detector
from app.ai.duplicate_detector import find_potential_duplicates
from app.ai.report_generator import build_structured_issue_report
from app.ai.severity import RuleBasedSeverityEstimator
from app.core.config import settings
from app.core.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models import (
    AIDetection,
    AuditLog,
    CitizenFeedback,
    Complaint,
    ComplaintCategory,
    ComplaintImage,
    ComplaintStatusHistory,
    ComplaintSupporter,
    Department,
    DuplicateComplaint,
    SeverityAssessment,
    SystemSetting,
    User,
)
from app.schemas.complaints import (
    AIAnalyzeResponse,
    DetectionBoxOut,
    DuplicateCheckRequest,
    DuplicateMatchOut,
    FeedbackRequest,
    ReopenRequest,
    SeverityAssessmentOut,
)
from app.services.notifications import create_notification
from app.services.storage import validate_and_save_image

router = APIRouter(tags=["Complaints & AI"])

VALID_CATEGORIES = {
    "pothole",
    "road_crack",
    "damaged_road_surface",
    "broken_streetlight",
    "overflowing_garbage_bin",
    "garbage_accumulation",
    "open_or_damaged_manhole",
    "blocked_drainage",
    "waterlogging",
    "damaged_road_sign",
}


def _get_setting(db: Session, key: str, default: dict) -> dict:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return row.value_json if row and isinstance(row.value_json, dict) else default


def _generate_complaint_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = db.query(func.count(Complaint.id)).scalar() or 0
    seq = count + 1
    while True:
        code = f"CV-{year}-{seq:05d}"
        exists = db.query(Complaint.id).filter(Complaint.complaint_code == code).first()
        if not exists:
            return code
        seq += 1


def _serialize_complaint(c: Complaint, include_private: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": c.id,
        "complaint_code": c.complaint_code,
        "category": c.category,
        "ai_predicted_category": c.ai_predicted_category,
        "user_corrected_category": c.user_corrected_category,
        "title": c.title,
        "description": c.description,
        "latitude": c.latitude,
        "longitude": c.longitude,
        "address": c.address,
        "ward_area": c.ward_area,
        "location_type": c.location_type,
        "severity": c.severity,
        "ai_confidence": c.ai_confidence,
        "priority_score": c.priority_score,
        "status": c.status,
        "department_id": c.department_id,
        "department_name": c.department.name if c.department else None,
        "assigned_officer_id": c.assigned_officer_id,
        "assigned_officer_name": (
            c.assigned_officer.user.full_name
            if c.assigned_officer and c.assigned_officer.user
            else None
        ),
        "authority_remarks": c.authority_remarks,
        "ai_summary_report": c.ai_summary_report,
        "support_count": c.support_count,
        "is_demo_data": c.is_demo_data,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        "images": [
            {
                "id": img.id,
                "image_type": img.image_type,
                "file_url": f"/api/files/{img.file_path}",
                "annotated_url": f"/api/files/{img.annotated_path}" if img.annotated_path else None,
                "mime_type": img.mime_type,
                "created_at": img.created_at.isoformat(),
            }
            for img in (c.images or [])
        ],
        "detections": [
            {
                "id": det.id,
                "model_name": det.model_name,
                "is_demo_mode": det.is_demo_mode,
                "detected_class": det.detected_class,
                "confidence": det.confidence,
                "bbox_x1": det.bbox_x1,
                "bbox_y1": det.bbox_y1,
                "bbox_x2": det.bbox_x2,
                "bbox_y2": det.bbox_y2,
                "area_ratio": det.area_ratio,
            }
            for det in (c.detections or [])
        ],
        "severity_assessments": [
            {
                "severity_level": sa.severity_level,
                "score": sa.score,
                "defect_size_score": sa.defect_size_score,
                "confidence_factor": sa.confidence_factor,
                "defect_count": sa.defect_count,
                "location_risk_factor": sa.location_risk_factor,
                "traffic_obstruction_risk": sa.traffic_obstruction_risk,
                "reasoning": sa.reasoning,
                "model_type": sa.model_type,
            }
            for sa in (c.severity_assessments or [])
        ],
        "status_history": [
            {
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "remarks": h.remarks,
                "created_at": h.created_at.isoformat(),
            }
            for h in (c.status_history or [])
        ],
        "feedback": [
            {
                "rating": f.rating,
                "comment": f.comment,
                "issue_resolved_confirmed": f.issue_resolved_confirmed,
                "created_at": f.created_at.isoformat(),
            }
            for f in (c.feedback or [])
        ],
    }
    if include_private and c.citizen:
        data["citizen"] = {
            "id": c.citizen.id,
            "full_name": c.citizen.full_name,
            "email": c.citizen.email,
            "phone": c.citizen.phone,
        }
    return data


@router.get("/api/categories")
def list_categories(db: Session = Depends(get_db)):
    cats = (
        db.query(ComplaintCategory)
        .options(joinedload(ComplaintCategory.department))
        .filter(ComplaintCategory.is_active.is_(True))
        .order_by(ComplaintCategory.id)
        .all()
    )
    return [
        {
            "id": cat.id,
            "slug": cat.slug,
            "name": cat.name,
            "description": cat.description,
            "department_id": cat.department_id,
            "department_name": cat.department.name if cat.department else None,
            "default_severity_weight": cat.default_severity_weight,
        }
        for cat in cats
    ]


@router.post("/api/ai/analyze-image", response_model=AIAnalyzeResponse)
async def analyze_civic_image(
    file: UploadFile = File(...),
    location_type: str = Form("urban_road"),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    address: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rel_path, mime_type, size_bytes, sha256_hash, abs_path = await validate_and_save_image(file, subfolder="uploads")

    ai_cfg = _get_setting(db, "ai_model", {"confidence_threshold": 0.30, "prefer_yolo_if_available": True})
    sev_thresholds = _get_setting(db, "severity_thresholds", {})

    detector = get_civic_detector(prefer_yolo=bool(ai_cfg.get("prefer_yolo_if_available", True)))
    det_res = detector.detect(
        image_path=abs_path,
        annotated_output_dir=settings.storage_path / "annotated",
        confidence_threshold=float(ai_cfg.get("confidence_threshold", settings.AI_CONFIDENCE_THRESHOLD)),
    )

    estimator = RuleBasedSeverityEstimator()
    sev_res = estimator.assess(
        category=det_res.primary_category,
        detections=det_res.detections,
        location_type=location_type,
        thresholds=sev_thresholds,
    )

    dept_code = CATEGORY_TO_DEPARTMENT_CODE.get(det_res.primary_category, "INFRA")
    dept = db.query(Department).filter(Department.code == dept_code).first()

    structured_report = build_structured_issue_report(
        category=det_res.primary_category,
        detection_result=det_res,
        severity_result=sev_res,
        latitude=latitude if latitude is not None else 0.0,
        longitude=longitude if longitude is not None else 0.0,
        address=address,
        department_name=dept.name if dept else None,
    )

    return AIAnalyzeResponse(
        temp_image_rel_path=rel_path,
        annotated_image_rel_path=det_res.annotated_image_rel_path,
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        image_width=det_res.image_width,
        image_height=det_res.image_height,
        model_name=det_res.model_name,
        model_version=det_res.model_version,
        is_demo_mode=det_res.is_demo_mode,
        demo_notice=det_res.demo_notice,
        primary_category=det_res.primary_category,
        primary_confidence=det_res.primary_confidence,
        detections=[
            DetectionBoxOut(
                detected_class=d.detected_class,
                confidence=d.confidence,
                bbox_x1=d.bbox_x1,
                bbox_y1=d.bbox_y1,
                bbox_x2=d.bbox_x2,
                bbox_y2=d.bbox_y2,
                area_ratio=d.area_ratio,
            )
            for d in det_res.detections
        ],
        severity_assessment=SeverityAssessmentOut(
            severity_level=sev_res.severity_level,
            score=sev_res.score,
            defect_size_score=sev_res.defect_size_score,
            confidence_factor=sev_res.confidence_factor,
            defect_count=sev_res.defect_count,
            location_risk_factor=sev_res.location_risk_factor,
            traffic_obstruction_risk=sev_res.traffic_obstruction_risk,
            reasoning=sev_res.reasoning,
            model_type=sev_res.model_type,
        ),
        recommended_department_id=dept.id if dept else None,
        recommended_department_name=dept.name if dept else None,
        structured_report=structured_report,
        embedding=det_res.embedding,
    )


@router.post("/api/complaints/check-duplicates", response_model=List[DuplicateMatchOut])
def check_duplicates(
    payload: DuplicateCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dup_cfg = _get_setting(db, "duplicate_detection", {"radius_meters": 120, "lookback_days": 30})
    matches = find_potential_duplicates(
        db=db,
        latitude=payload.latitude,
        longitude=payload.longitude,
        category=payload.category,
        embedding=payload.embedding,
        radius_meters=float(dup_cfg.get("radius_meters", settings.DUPLICATE_RADIUS_METERS)),
        lookback_days=int(dup_cfg.get("lookback_days", settings.DUPLICATE_LOOKBACK_DAYS)),
    )
    return [DuplicateMatchOut(**m) for m in matches]


@router.post("/api/complaints", status_code=status.HTTP_201_CREATED)
async def submit_complaint(
    request: Request,
    category: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    address: Optional[str] = Form(None),
    ward_area: Optional[str] = Form(None),
    location_type: str = Form("urban_road"),
    title: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    ai_predicted_category: Optional[str] = Form(None),
    pre_analyzed_paths_json: Optional[str] = Form(None),
    confirmed_not_duplicate_of_id: Optional[int] = Form(None),
    files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(require_roles("citizen", "admin", "authority")),
    db: Session = Depends(get_db),
):
    if category not in VALID_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid category '{category}'.")
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        raise HTTPException(status_code=400, detail="Latitude/longitude out of valid geographic bounds.")

    saved_images: List[tuple[str, str, int, str, Path]] = []
    # Reuse already-uploaded/analyzed images from Step 1/2 if provided safely
    if pre_analyzed_paths_json:
        try:
            rel_list = json.loads(pre_analyzed_paths_json)
            if isinstance(rel_list, list):
                storage_root = settings.storage_path.resolve()
                for rel in rel_list[:5]:
                    if isinstance(rel, str) and rel.startswith("uploads/"):
                        candidate = (storage_root / rel).resolve()
                        if str(candidate).startswith(str(storage_root)) and candidate.exists():
                            with Image.open(candidate) as im:
                                fmt = (im.format or "JPEG").upper()
                                mime = "image/jpeg" if fmt == "JPEG" else f"image/{fmt.lower()}"
                            import hashlib

                            raw = candidate.read_bytes()
                            saved_images.append(
                                (rel, mime, len(raw), hashlib.sha256(raw).hexdigest(), candidate)
                            )
        except json.JSONDecodeError:
            pass

    for up in files[:5]:
        if up.filename:
            saved_images.append(await validate_and_save_image(up, subfolder="uploads"))

    if not saved_images:
        raise HTTPException(status_code=400, detail="At least one valid photograph is required.")

    # Run CV detection on primary image
    ai_cfg = _get_setting(db, "ai_model", {"confidence_threshold": 0.30, "prefer_yolo_if_available": True})
    sev_thresholds = _get_setting(db, "severity_thresholds", {})
    detector = get_civic_detector(prefer_yolo=bool(ai_cfg.get("prefer_yolo_if_available", True)))

    primary_rel, primary_mime, primary_size, primary_hash, primary_abs = saved_images[0]
    det_res = detector.detect(
        image_path=primary_abs,
        annotated_output_dir=settings.storage_path / "annotated",
        confidence_threshold=float(ai_cfg.get("confidence_threshold", settings.AI_CONFIDENCE_THRESHOLD)),
    )

    estimator = RuleBasedSeverityEstimator()
    sev_res = estimator.assess(
        category=category,
        detections=det_res.detections,
        location_type=location_type,
        thresholds=sev_thresholds,
    )

    cat_row = db.query(ComplaintCategory).filter(ComplaintCategory.slug == category).first()
    dept_id = cat_row.department_id if cat_row else None
    if not dept_id:
        dept_code = CATEGORY_TO_DEPARTMENT_CODE.get(category, "INFRA")
        dept = db.query(Department).filter(Department.code == dept_code).first()
        dept_id = dept.id if dept else None
    dept_obj = db.query(Department).filter(Department.id == dept_id).first() if dept_id else None

    structured_report = build_structured_issue_report(
        category=category,
        detection_result=det_res,
        severity_result=sev_res,
        latitude=latitude,
        longitude=longitude,
        address=address,
        department_name=dept_obj.name if dept_obj else None,
    )

    code = _generate_complaint_code(db)
    user_corrected = category if (ai_predicted_category and ai_predicted_category != category) else None
    complaint = Complaint(
        complaint_code=code,
        citizen_id=current_user.id,
        category=category,
        ai_predicted_category=ai_predicted_category or det_res.primary_category,
        user_corrected_category=user_corrected,
        title=title.strip() if title else f"{category.replace('_', ' ').title()} Issue",
        description=description.strip() if description else None,
        latitude=latitude,
        longitude=longitude,
        address=address.strip() if address else None,
        ward_area=ward_area.strip() if ward_area else None,
        location_type=location_type,
        severity=sev_res.severity_level,
        ai_confidence=det_res.primary_confidence,
        priority_score=sev_res.score,
        department_id=dept_id,
        status="AI_ANALYZED",
        ai_summary_report=structured_report,
        is_demo_data=False,
    )
    db.add(complaint)
    db.flush()

    for idx, (rel, mime, sz, sh, abs_p) in enumerate(saved_images):
        if idx == 0:
            emb = det_res.embedding
            ann_path = det_res.annotated_image_rel_path
        else:
            from app.ai.detector import compute_visual_embedding

            with Image.open(abs_p) as im:
                emb = compute_visual_embedding(im)
            ann_path = None

        c_img = ComplaintImage(
            complaint_id=complaint.id,
            image_type="ORIGINAL",
            file_path=rel,
            annotated_path=ann_path,
            mime_type=mime,
            file_size_bytes=sz,
            sha256_hash=sh,
            embedding_json=emb,
            uploaded_by=current_user.id,
        )
        db.add(c_img)
        db.flush()

        if idx == 0:
            for d in det_res.detections:
                db.add(
                    AIDetection(
                        complaint_id=complaint.id,
                        image_id=c_img.id,
                        model_name=det_res.model_name,
                        model_version=det_res.model_version,
                        is_demo_mode=det_res.is_demo_mode,
                        detected_class=d.detected_class,
                        confidence=d.confidence,
                        bbox_x1=d.bbox_x1,
                        bbox_y1=d.bbox_y1,
                        bbox_x2=d.bbox_x2,
                        bbox_y2=d.bbox_y2,
                        area_ratio=d.area_ratio,
                        raw_metadata_json=d.metadata,
                    )
                )

    db.add(
        SeverityAssessment(
            complaint_id=complaint.id,
            severity_level=sev_res.severity_level,
            score=sev_res.score,
            defect_size_score=sev_res.defect_size_score,
            confidence_factor=sev_res.confidence_factor,
            defect_count=sev_res.defect_count,
            location_risk_factor=sev_res.location_risk_factor,
            traffic_obstruction_risk=sev_res.traffic_obstruction_risk,
            reasoning=sev_res.reasoning,
            model_type=sev_res.model_type,
        )
    )

    db.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            previous_status=None,
            new_status="SUBMITTED",
            changed_by=current_user.id,
            remarks="Complaint submitted by citizen.",
        )
    )
    db.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            previous_status="SUBMITTED",
            new_status="AI_ANALYZED",
            changed_by=current_user.id,
            remarks=f"AI analyzed issue ({det_res.primary_category}, severity {sev_res.severity_level}).",
        )
    )

    if confirmed_not_duplicate_of_id:
        matched = db.query(Complaint).filter(Complaint.id == confirmed_not_duplicate_of_id).first()
        if matched:
            from app.ai.duplicate_detector import haversine_meters

            dist = haversine_meters(latitude, longitude, matched.latitude, matched.longitude)
            db.add(
                DuplicateComplaint(
                    source_complaint_id=complaint.id,
                    matched_complaint_id=matched.id,
                    distance_meters=round(dist, 1),
                    category_match=(matched.category == category),
                    citizen_action="CONFIRMED_NEW",
                )
            )

    create_notification(
        db,
        user_id=current_user.id,
        complaint_id=complaint.id,
        event_type="COMPLAINT_SUBMITTED",
        title=f"Complaint {code} Submitted",
        message=f"Your {category.replace('_', ' ')} report was analyzed ({sev_res.severity_level} severity) and routed to {dept_obj.name if dept_obj else 'Municipal Review'}.",
    )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="COMPLAINT_CREATED",
            entity_type="complaint",
            entity_id=code,
            details_json={"category": category, "severity": sev_res.severity_level},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()

    created = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.department),
            joinedload(Complaint.images),
            joinedload(Complaint.detections),
            joinedload(Complaint.severity_assessments),
            joinedload(Complaint.status_history),
        )
        .filter(Complaint.id == complaint.id)
        .first()
    )
    return _serialize_complaint(created, include_private=True)


@router.post("/api/complaints/{complaint_id}/support")
def support_existing_complaint(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    existing = (
        db.query(ComplaintSupporter)
        .filter(ComplaintSupporter.complaint_id == complaint_id, ComplaintSupporter.user_id == current_user.id)
        .first()
    )
    if existing:
        return {
            "complaint_code": comp.complaint_code,
            "support_count": comp.support_count,
            "message": "You have already supported this complaint.",
        }

    db.add(ComplaintSupporter(complaint_id=complaint_id, user_id=current_user.id))
    comp.support_count = (comp.support_count or 1) + 1
    comp.priority_score = min(99.5, round((comp.priority_score or 50.0) + 1.5, 1))
    db.add(
        DuplicateComplaint(
            source_complaint_id=None,
            matched_complaint_id=comp.id,
            distance_meters=0.0,
            category_match=True,
            citizen_action="SUPPORTED_EXISTING",
        )
    )
    create_notification(
        db,
        user_id=current_user.id,
        complaint_id=comp.id,
        event_type="DUPLICATE_SUPPORTED",
        title=f"Supported Existing Report {comp.complaint_code}",
        message=f"You endorsed existing complaint {comp.complaint_code} ({comp.status}). You will receive status updates.",
    )
    db.commit()
    return {
        "complaint_code": comp.complaint_code,
        "status": comp.status,
        "support_count": comp.support_count,
        "message": f"Thank you! Your support has been added to {comp.complaint_code}.",
    }


@router.get("/api/complaints/public/stats")
def get_public_platform_stats(db: Session = Depends(get_db)):
    total = db.query(func.count(Complaint.id)).scalar() or 0
    resolved = db.query(func.count(Complaint.id)).filter(Complaint.status.in_(["RESOLVED", "CLOSED"])).scalar() or 0
    active = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.status.notin_(["RESOLVED", "CLOSED", "REJECTED"]))
        .scalar()
        or 0
    )
    depts = db.query(func.count(Department.id)).filter(Department.is_active.is_(True)).scalar() or 0

    resolved_rows = db.query(Complaint).filter(Complaint.resolved_at.isnot(None)).all()
    avg_hours = 0.0
    if resolved_rows:
        diffs = []
        for r in resolved_rows:
            c_ts = r.created_at.replace(tzinfo=timezone.utc) if r.created_at.tzinfo is None else r.created_at
            r_ts = r.resolved_at.replace(tzinfo=timezone.utc) if r.resolved_at.tzinfo is None else r.resolved_at
            diffs.append(max(0.5, (r_ts - c_ts).total_seconds() / 3600.0))
        avg_hours = round(sum(diffs) / len(diffs), 1)

    return {
        "total_complaints": total,
        "resolved_complaints": resolved,
        "active_complaints": active,
        "active_departments": depts,
        "avg_resolution_hours": avg_hours,
        "resolution_rate_pct": round((resolved / total) * 100.0, 1) if total > 0 else 0.0,
    }


@router.get("/api/complaints/public/recent")
def get_recent_public_reports(limit: int = Query(6, ge=1, le=20), db: Session = Depends(get_db)):
    rows = (
        db.query(Complaint)
        .options(joinedload(Complaint.department), joinedload(Complaint.images))
        .filter(Complaint.status != "REJECTED")
        .order_by(desc(Complaint.created_at))
        .limit(limit)
        .all()
    )
    # Strip private citizen PII
    return [
        {
            "id": r.id,
            "complaint_code": r.complaint_code,
            "category": r.category,
            "title": r.title,
            "ward_area": r.ward_area,
            "address": r.address,
            "severity": r.severity,
            "status": r.status,
            "department_name": r.department.name if r.department else None,
            "support_count": r.support_count,
            "is_demo_data": r.is_demo_data,
            "created_at": r.created_at.isoformat(),
            "thumbnail_url": f"/api/files/{r.images[0].annotated_path or r.images[0].file_path}" if r.images else None,
        }
        for r in rows
    ]


@router.get("/api/complaints/track/{complaint_code}")
def track_complaint_by_code(complaint_code: str, db: Session = Depends(get_db)):
    comp = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.department),
            joinedload(Complaint.images),
            joinedload(Complaint.detections),
            joinedload(Complaint.severity_assessments),
            joinedload(Complaint.status_history),
            joinedload(Complaint.feedback),
        )
        .filter(Complaint.complaint_code == complaint_code.strip().upper())
        .first()
    )
    if not comp:
        raise HTTPException(status_code=404, detail=f"Complaint ID '{complaint_code}' was not found.")
    return _serialize_complaint(comp, include_private=False)


@router.get("/api/complaints/my")
def list_my_complaints(
    search: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    sort_by: str = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.department),
            joinedload(Complaint.images),
            joinedload(Complaint.status_history),
            joinedload(Complaint.feedback),
        )
        .filter(Complaint.citizen_id == current_user.id)
    )
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Complaint.complaint_code.ilike(like))
            | (Complaint.address.ilike(like))
            | (Complaint.description.ilike(like))
        )
    if status_filter:
        q = q.filter(Complaint.status == status_filter)
    if category:
        q = q.filter(Complaint.category == category)
    if severity:
        q = q.filter(Complaint.severity == severity)

    if sort_by == "oldest":
        q = q.order_by(Complaint.created_at.asc())
    elif sort_by == "priority":
        q = q.order_by(Complaint.priority_score.desc())
    else:
        q = q.order_by(Complaint.created_at.desc())

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()

    all_mine = db.query(Complaint.status).filter(Complaint.citizen_id == current_user.id).all()
    summary = {
        "total": len(all_mine),
        "pending": sum(1 for (s,) in all_mine if s in {"SUBMITTED", "AI_ANALYZED", "UNDER_REVIEW", "VERIFIED", "REOPENED"}),
        "in_progress": sum(1 for (s,) in all_mine if s in {"ASSIGNED", "IN_PROGRESS"}),
        "resolved": sum(1 for (s,) in all_mine if s in {"RESOLVED", "CLOSED"}),
    }

    return {
        "summary": summary,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_complaint(c, include_private=True) for c in items],
    }


@router.get("/api/complaints/{complaint_id}")
def get_complaint_detail(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.citizen),
            joinedload(Complaint.department),
            joinedload(Complaint.assigned_officer),
            joinedload(Complaint.images),
            joinedload(Complaint.detections),
            joinedload(Complaint.severity_assessments),
            joinedload(Complaint.status_history),
            joinedload(Complaint.feedback),
        )
        .filter(Complaint.id == complaint_id)
        .first()
    )
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    role_name = current_user.role.name if current_user.role else "citizen"
    if role_name == "citizen" and comp.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only view full details of your own complaints.")
    if role_name == "field_officer":
        officer_id = current_user.field_officer_profile.id if current_user.field_officer_profile else -1
        if comp.assigned_officer_id != officer_id:
            raise HTTPException(status_code=403, detail="Complaint is not assigned to you.")

    return _serialize_complaint(comp, include_private=(role_name in {"authority", "admin"} or comp.citizen_id == current_user.id))


@router.post("/api/complaints/{complaint_id}/evidence")
async def add_additional_evidence(
    complaint_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    role_name = current_user.role.name if current_user.role else "citizen"
    if role_name == "citizen" and comp.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the complaint owner can add citizen evidence.")

    rel_path, mime_type, size_bytes, sha256_hash, abs_path = await validate_and_save_image(file, subfolder="uploads")
    from app.ai.detector import compute_visual_embedding

    with Image.open(abs_path) as im:
        emb = compute_visual_embedding(im)

    img_rec = ComplaintImage(
        complaint_id=comp.id,
        image_type="ADDITIONAL_EVIDENCE",
        file_path=rel_path,
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        embedding_json=emb,
        uploaded_by=current_user.id,
    )
    db.add(img_rec)
    comp.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "id": img_rec.id,
        "image_type": img_rec.image_type,
        "file_url": f"/api/files/{rel_path}",
        "message": "Additional evidence uploaded.",
    }


@router.post("/api/complaints/{complaint_id}/feedback")
def submit_citizen_feedback(
    complaint_id: int,
    payload: FeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if comp.citizen_id != current_user.id and (current_user.role.name if current_user.role else "") != "admin":
        raise HTTPException(status_code=403, detail="Only the reporting citizen can submit feedback.")
    if comp.status not in {"RESOLVED", "CLOSED"}:
        raise HTTPException(status_code=400, detail="Feedback can only be submitted after complaint resolution.")

    fb = CitizenFeedback(
        complaint_id=comp.id,
        citizen_id=current_user.id,
        rating=payload.rating,
        comment=payload.comment,
        issue_resolved_confirmed=payload.issue_resolved_confirmed,
    )
    db.add(fb)
    if payload.issue_resolved_confirmed and comp.status == "RESOLVED":
        prev = comp.status
        comp.status = "CLOSED"
        db.add(
            ComplaintStatusHistory(
                complaint_id=comp.id,
                previous_status=prev,
                new_status="CLOSED",
                changed_by=current_user.id,
                remarks="Citizen confirmed issue resolution via feedback.",
            )
        )
    db.commit()
    return {"message": "Feedback recorded. Thank you!", "status": comp.status}


@router.post("/api/complaints/{complaint_id}/reopen")
def reopen_complaint(
    complaint_id: int,
    payload: ReopenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if comp.citizen_id != current_user.id and (current_user.role.name if current_user.role else "") not in {"authority", "admin"}:
        raise HTTPException(status_code=403, detail="Not authorized to reopen this complaint.")
    if comp.status not in {"RESOLVED", "CLOSED"}:
        raise HTTPException(status_code=400, detail="Only RESOLVED or CLOSED complaints can be reopened.")

    prev = comp.status
    comp.status = "REOPENED"
    comp.resolved_at = None
    db.add(
        ComplaintStatusHistory(
            complaint_id=comp.id,
            previous_status=prev,
            new_status="REOPENED",
            changed_by=current_user.id,
            remarks=f"Reopened: {payload.reason}",
        )
    )
    create_notification(
        db,
        user_id=comp.citizen_id,
        complaint_id=comp.id,
        event_type="COMPLAINT_REOPENED",
        title=f"Complaint {comp.complaint_code} Reopened",
        message=f"Complaint {comp.complaint_code} was reopened for re-inspection: {payload.reason}",
    )
    db.commit()
    return {"message": "Complaint reopened for municipal re-inspection.", "status": comp.status}
