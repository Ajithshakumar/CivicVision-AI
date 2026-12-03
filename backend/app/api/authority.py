import csv
from datetime import datetime, timedelta, timezone
import io
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, joinedload

from app.ai.report_generator import answer_authority_query
from app.api.complaints import _serialize_complaint
from app.core.deps import require_roles
from app.database.session import get_db
from app.models import (
    AuditLog,
    Complaint,
    ComplaintAssignment,
    ComplaintStatusHistory,
    Department,
    DuplicateComplaint,
    FieldOfficer,
    User,
)
from app.schemas.complaints import (
    AssignComplaintRequest,
    AssistantQueryRequest,
    UpdateStatusRequest,
    VerifyComplaintRequest,
)
from app.services.notifications import create_notification

router = APIRouter(prefix="/api/authority", tags=["Municipal Authority"])

VALID_TRANSITIONS = {
    "SUBMITTED": {"AI_ANALYZED", "UNDER_REVIEW", "VERIFIED", "REJECTED"},
    "AI_ANALYZED": {"UNDER_REVIEW", "VERIFIED", "ASSIGNED", "REJECTED"},
    "UNDER_REVIEW": {"VERIFIED", "ASSIGNED", "REJECTED"},
    "REOPENED": {"UNDER_REVIEW", "VERIFIED", "ASSIGNED", "REJECTED"},
    "VERIFIED": {"ASSIGNED", "IN_PROGRESS", "REJECTED"},
    "ASSIGNED": {"IN_PROGRESS", "RESOLVED", "REJECTED"},
    "IN_PROGRESS": {"RESOLVED", "ASSIGNED"},
    "RESOLVED": {"CLOSED", "REOPENED"},
    "CLOSED": {"REOPENED"},
    "REJECTED": {"UNDER_REVIEW"},
}


@router.get("/departments")
def list_departments_and_officers(
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    depts = db.query(Department).filter(Department.is_active.is_(True)).order_by(Department.id).all()
    officers = (
        db.query(FieldOfficer)
        .options(joinedload(FieldOfficer.user), joinedload(FieldOfficer.department))
        .all()
    )
    return {
        "departments": [
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "sla_hours": d.sla_hours,
                "description": d.description,
            }
            for d in depts
        ],
        "field_officers": [
            {
                "id": o.id,
                "user_id": o.user_id,
                "full_name": o.user.full_name if o.user else "Officer",
                "email": o.user.email if o.user else None,
                "department_id": o.department_id,
                "department_name": o.department.name if o.department else None,
                "badge_number": o.badge_number,
                "zone": o.zone,
                "availability_status": o.availability_status,
            }
            for o in officers
        ],
    }


@router.get("/complaints")
def list_all_complaints(
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    department_id: Optional[int] = Query(None),
    ward_area: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    q = db.query(Complaint).options(
        joinedload(Complaint.citizen),
        joinedload(Complaint.department),
        joinedload(Complaint.assigned_officer).joinedload(FieldOfficer.user),
        joinedload(Complaint.images),
        joinedload(Complaint.detections),
        joinedload(Complaint.severity_assessments),
        joinedload(Complaint.status_history),
        joinedload(Complaint.feedback),
    )

    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Complaint.complaint_code.ilike(like))
            | (Complaint.address.ilike(like))
            | (Complaint.ward_area.ilike(like))
            | (Complaint.description.ilike(like))
        )
    if status:
        q = q.filter(Complaint.status == status)
    if severity:
        q = q.filter(Complaint.severity == severity)
    if category:
        q = q.filter(Complaint.category == category)
    if department_id:
        q = q.filter(Complaint.department_id == department_id)
    if ward_area:
        q = q.filter(Complaint.ward_area.ilike(f"%{ward_area.strip()}%"))
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from)
            q = q.filter(Complaint.created_at >= dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to) + timedelta(days=1)
            q = q.filter(Complaint.created_at <= dt_to)
        except ValueError:
            pass

    total = q.count()
    items = (
        q.order_by(desc(Complaint.priority_score), desc(Complaint.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_complaint(c, include_private=True) for c in items],
    }


@router.get("/complaints/{complaint_id}/duplicates")
def get_complaint_duplicates(
    complaint_id: int,
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    from app.ai.duplicate_detector import find_potential_duplicates

    primary_emb = None
    for img in comp.images:
        if img.embedding_json:
            primary_emb = img.embedding_json
            break

    nearby = find_potential_duplicates(
        db=db,
        latitude=comp.latitude,
        longitude=comp.longitude,
        category=comp.category,
        embedding=primary_emb,
        radius_meters=200.0,
        lookback_days=45,
        exclude_complaint_id=comp.id,
    )
    recorded_links = (
        db.query(DuplicateComplaint)
        .filter(
            (DuplicateComplaint.source_complaint_id == comp.id)
            | (DuplicateComplaint.matched_complaint_id == comp.id)
        )
        .all()
    )
    return {
        "nearby_candidates": nearby,
        "recorded_links": [
            {
                "id": link.id,
                "source_complaint_id": link.source_complaint_id,
                "matched_complaint_id": link.matched_complaint_id,
                "distance_meters": link.distance_meters,
                "citizen_action": link.citizen_action,
            }
            for link in recorded_links
        ],
    }


@router.post("/complaints/{complaint_id}/verify")
def verify_or_reject_complaint(
    complaint_id: int,
    payload: VerifyComplaintRequest,
    request: Request,
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    prev = comp.status
    new_status = "VERIFIED" if payload.approved else "REJECTED"
    comp.status = new_status
    comp.authority_remarks = payload.remarks.strip()
    if payload.department_id:
        dept = db.query(Department).filter(Department.id == payload.department_id).first()
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found.")
        comp.department_id = dept.id

    db.add(
        ComplaintStatusHistory(
            complaint_id=comp.id,
            previous_status=prev,
            new_status=new_status,
            changed_by=current_user.id,
            remarks=payload.remarks.strip(),
        )
    )
    create_notification(
        db,
        user_id=comp.citizen_id,
        complaint_id=comp.id,
        event_type="COMPLAINT_VERIFIED" if payload.approved else "COMPLAINT_REJECTED",
        title=f"Complaint {comp.complaint_code} {'Verified' if payload.approved else 'Rejected'}",
        message=f"Municipal authority reviewed {comp.complaint_code}: {payload.remarks.strip()}",
    )
    db.add(
        AuditLog(
            user_id=current_user.id,
            action=f"COMPLAINT_{new_status}",
            entity_type="complaint",
            entity_id=comp.complaint_code,
            details_json={"previous": prev, "new": new_status, "remarks": payload.remarks},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {"complaint_code": comp.complaint_code, "status": comp.status, "message": f"Complaint marked as {new_status}."}


@router.post("/complaints/{complaint_id}/assign")
def assign_complaint(
    complaint_id: int,
    payload: AssignComplaintRequest,
    request: Request,
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    officer = None
    if payload.field_officer_id:
        officer = (
            db.query(FieldOfficer)
            .options(joinedload(FieldOfficer.user))
            .filter(FieldOfficer.id == payload.field_officer_id)
            .first()
        )
        if not officer:
            raise HTTPException(status_code=404, detail="Field officer not found.")

    # Deactivate old active assignments
    db.query(ComplaintAssignment).filter(
        ComplaintAssignment.complaint_id == comp.id, ComplaintAssignment.is_active.is_(True)
    ).update({"is_active": False})

    prev = comp.status
    comp.department_id = dept.id
    comp.assigned_officer_id = officer.id if officer else None
    comp.status = "ASSIGNED"
    if payload.notes:
        comp.authority_remarks = payload.notes.strip()

    db.add(
        ComplaintAssignment(
            complaint_id=comp.id,
            department_id=dept.id,
            field_officer_id=officer.id if officer else None,
            assigned_by=current_user.id,
            notes=payload.notes,
            is_active=True,
        )
    )
    db.add(
        ComplaintStatusHistory(
            complaint_id=comp.id,
            previous_status=prev,
            new_status="ASSIGNED",
            changed_by=current_user.id,
            remarks=f"Assigned to {dept.name}" + (f" ({officer.user.full_name})" if officer and officer.user else ""),
        )
    )
    create_notification(
        db,
        user_id=comp.citizen_id,
        complaint_id=comp.id,
        event_type="COMPLAINT_ASSIGNED",
        title=f"Complaint {comp.complaint_code} Assigned",
        message=f"Assigned to {dept.name}" + (f" — Field Officer: {officer.user.full_name}" if officer and officer.user else ""),
    )
    if officer and officer.user_id:
        create_notification(
            db,
            user_id=officer.user_id,
            complaint_id=comp.id,
            event_type="OFFICER_TASK_ASSIGNED",
            title=f"New Field Task: {comp.complaint_code}",
            message=f"{comp.severity} severity {comp.category.replace('_', ' ')} assigned at {comp.address or 'coordinates on map'}.",
        )
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="COMPLAINT_ASSIGNED",
            entity_type="complaint",
            entity_id=comp.complaint_code,
            details_json={"department_id": dept.id, "field_officer_id": officer.id if officer else None},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {"complaint_code": comp.complaint_code, "status": comp.status, "message": "Complaint assigned successfully."}


@router.post("/complaints/{complaint_id}/status")
def update_complaint_status(
    complaint_id: int,
    payload: UpdateStatusRequest,
    request: Request,
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).options(joinedload(Complaint.images)).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    target = payload.new_status.strip().upper()
    prev = comp.status
    allowed = VALID_TRANSITIONS.get(prev, set())
    if target != prev and target not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid lifecycle transition from '{prev}' to '{target}'. Allowed: {sorted(allowed)}",
        )

    if target == "RESOLVED":
        has_after_photo = any(img.image_type == "AFTER_REPAIR" for img in comp.images)
        if not has_after_photo and not payload.remarks:
            raise HTTPException(
                status_code=400,
                detail="Resolving a complaint requires repair evidence or explicit verification remarks.",
            )
        comp.resolved_at = datetime.now(timezone.utc)

    comp.status = target
    if payload.remarks:
        comp.authority_remarks = payload.remarks.strip()

    db.add(
        ComplaintStatusHistory(
            complaint_id=comp.id,
            previous_status=prev,
            new_status=target,
            changed_by=current_user.id,
            remarks=payload.remarks or f"Status updated to {target}.",
        )
    )

    event_map = {
        "IN_PROGRESS": "WORK_STARTED",
        "RESOLVED": "COMPLAINT_RESOLVED",
        "REJECTED": "COMPLAINT_REJECTED",
        "VERIFIED": "COMPLAINT_VERIFIED",
    }
    create_notification(
        db,
        user_id=comp.citizen_id,
        complaint_id=comp.id,
        event_type=event_map.get(target, "STATUS_UPDATED"),
        title=f"Complaint {comp.complaint_code}: {target.replace('_', ' ')}",
        message=payload.remarks or f"Status changed from {prev} to {target}.",
    )
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="COMPLAINT_STATUS_CHANGED",
            entity_type="complaint",
            entity_id=comp.complaint_code,
            details_json={"previous": prev, "new": target, "remarks": payload.remarks},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {"complaint_code": comp.complaint_code, "status": comp.status}


@router.get("/map-issues")
def get_map_issues(
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    current_user: User = Depends(require_roles("authority", "admin", "field_officer")),
    db: Session = Depends(get_db),
):
    q = db.query(Complaint).options(joinedload(Complaint.department), joinedload(Complaint.images))
    if category:
        q = q.filter(Complaint.category == category)
    if status:
        q = q.filter(Complaint.status == status)
    if severity:
        q = q.filter(Complaint.severity == severity)

    rows = q.order_by(desc(Complaint.priority_score)).all()
    weight_map = {"LOW": 0.35, "MEDIUM": 0.6, "HIGH": 0.85, "CRITICAL": 1.0}
    return [
        {
            "id": r.id,
            "complaint_code": r.complaint_code,
            "category": r.category,
            "severity": r.severity,
            "status": r.status,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "address": r.address,
            "ward_area": r.ward_area,
            "department_name": r.department.name if r.department else None,
            "support_count": r.support_count,
            "priority_score": r.priority_score,
            "heat_weight": weight_map.get(r.severity, 0.5),
            "is_demo_data": r.is_demo_data,
            "created_at": r.created_at.isoformat(),
            "thumbnail_url": f"/api/files/{r.images[0].annotated_path or r.images[0].file_path}" if r.images else None,
        }
        for r in rows
    ]


@router.get("/analytics")
def get_analytics(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    include_demo: bool = Query(True),
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    q = db.query(Complaint).options(joinedload(Complaint.department))
    if not include_demo:
        q = q.filter(Complaint.is_demo_data.is_(False))
    if date_from:
        try:
            q = q.filter(Complaint.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(Complaint.created_at <= datetime.fromisoformat(date_to) + timedelta(days=1))
        except ValueError:
            pass

    rows = q.all()
    total = len(rows)
    pending_verification = sum(1 for r in rows if r.status in {"SUBMITTED", "AI_ANALYZED", "UNDER_REVIEW", "REOPENED"})
    high_count = sum(1 for r in rows if r.severity == "HIGH")
    critical_count = sum(1 for r in rows if r.severity == "CRITICAL")
    assigned_count = sum(1 for r in rows if r.status in {"ASSIGNED", "IN_PROGRESS"})
    resolved_count = sum(1 for r in rows if r.status in {"RESOLVED", "CLOSED"})

    resolution_hours_list = []
    for r in rows:
        if r.resolved_at:
            c_ts = r.created_at.replace(tzinfo=timezone.utc) if r.created_at.tzinfo is None else r.created_at
            r_ts = r.resolved_at.replace(tzinfo=timezone.utc) if r.resolved_at.tzinfo is None else r.resolved_at
            resolution_hours_list.append(max(0.5, (r_ts - c_ts).total_seconds() / 3600.0))
    avg_res_hours = round(sum(resolution_hours_list) / len(resolution_hours_list), 1) if resolution_hours_list else 0.0

    cat_counts: Dict[str, int] = {}
    sev_counts: Dict[str, int] = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    status_counts: Dict[str, int] = {}
    area_counts: Dict[str, int] = {}
    dept_stats: Dict[str, Dict[str, Any]] = {}
    trend_map: Dict[str, Dict[str, int]] = {}

    for r in rows:
        cat_counts[r.category] = cat_counts.get(r.category, 0) + 1
        sev_counts[r.severity] = sev_counts.get(r.severity, 0) + 1
        status_counts[r.status] = status_counts.get(r.status, 0) + 1
        area = r.ward_area or "Unspecified Ward"
        area_counts[area] = area_counts.get(area, 0) + 1

        dname = r.department.name if r.department else "Unassigned"
        if dname not in dept_stats:
            dept_stats[dname] = {"department": dname, "total": 0, "resolved": 0, "pending": 0}
        dept_stats[dname]["total"] += 1
        if r.status in {"RESOLVED", "CLOSED"}:
            dept_stats[dname]["resolved"] += 1
        elif r.status != "REJECTED":
            dept_stats[dname]["pending"] += 1

        day_key = r.created_at.strftime("%Y-%m-%d")
        if day_key not in trend_map:
            trend_map[day_key] = {"date": day_key, "reported": 0, "resolved": 0}
        trend_map[day_key]["reported"] += 1
        if r.status in {"RESOLVED", "CLOSED"}:
            trend_map[day_key]["resolved"] += 1

    dept_performance = []
    for ds in dept_stats.values():
        ds["resolution_rate"] = round((ds["resolved"] / ds["total"]) * 100.0, 1) if ds["total"] else 0.0
        dept_performance.append(ds)

    return {
        "kpis": {
            "total_reported": total,
            "pending_verification": pending_verification,
            "high_priority": high_count,
            "critical_issues": critical_count,
            "assigned_complaints": assigned_count,
            "resolved_complaints": resolved_count,
            "avg_resolution_hours": avg_res_hours,
            "resolution_rate_pct": round((resolved_count / total) * 100.0, 1) if total else 0.0,
        },
        "category_distribution": [
            {"category": k, "label": k.replace("_", " ").title(), "count": v}
            for k, v in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "severity_distribution": [{"severity": k, "count": v} for k, v in sev_counts.items()],
        "status_distribution": [{"status": k, "count": v} for k, v in status_counts.items()],
        "area_analysis": [
            {"area": k, "count": v} for k, v in sorted(area_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        ],
        "department_performance": sorted(dept_performance, key=lambda x: x["total"], reverse=True),
        "trend": [trend_map[k] for k in sorted(trend_map.keys())],
    }


@router.get("/reports/export")
def export_report(
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    q = db.query(Complaint).options(joinedload(Complaint.department))
    if status:
        q = q.filter(Complaint.status == status)
    if severity:
        q = q.filter(Complaint.severity == severity)
    rows = q.order_by(desc(Complaint.created_at)).all()

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Complaint ID",
                "Category",
                "Severity",
                "Status",
                "Department",
                "Ward/Area",
                "Address",
                "Latitude",
                "Longitude",
                "AI Confidence",
                "Priority Score",
                "Demo Record",
                "Created At",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r.complaint_code,
                    r.category,
                    r.severity,
                    r.status,
                    r.department.name if r.department else "",
                    r.ward_area or "",
                    r.address or "",
                    r.latitude,
                    r.longitude,
                    r.ai_confidence,
                    r.priority_score,
                    "Yes" if r.is_demo_data else "No",
                    r.created_at.isoformat(),
                ]
            )
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=civicvision_report.csv"},
        )

    # PDF export via ReportLab
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=A4)
    width, height = A4
    y = height - 48
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, "CivicVision AI - Municipal Infrastructure Report")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(40, y, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Records: {len(rows)}")
    y -= 26

    c.setFont("Helvetica-Bold", 9)
    c.drawString(40, y, "ID")
    c.drawString(125, y, "Category")
    c.drawString(245, y, "Severity")
    c.drawString(305, y, "Status")
    c.drawString(395, y, "Department")
    y -= 14
    c.line(40, y + 8, width - 40, y + 8)

    c.setFont("Helvetica", 8.5)
    for r in rows:
        if y < 50:
            c.showPage()
            y = height - 48
            c.setFont("Helvetica", 8.5)
        c.drawString(40, y, r.complaint_code)
        c.drawString(125, y, r.category.replace("_", " ")[:22])
        c.drawString(245, y, r.severity)
        c.drawString(305, y, r.status)
        c.drawString(395, y, (r.department.name if r.department else "Unassigned")[:28])
        y -= 14

    c.save()
    pdf_buf.seek(0)
    return Response(
        content=pdf_buf.read(),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=civicvision_report.pdf"},
    )


@router.post("/assistant/query")
def query_municipal_assistant(
    payload: AssistantQueryRequest,
    current_user: User = Depends(require_roles("authority", "admin")),
    db: Session = Depends(get_db),
):
    return answer_authority_query(db=db, query=payload.query, user_name=current_user.full_name)
