from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from app.ai.detector import compute_visual_embedding, render_annotated_image, DetectionBox
from app.core.config import settings
from app.models import (
    AIDetection,
    CitizenFeedback,
    Complaint,
    ComplaintAssignment,
    ComplaintImage,
    ComplaintStatusHistory,
    Department,
    FieldOfficer,
    Notification,
    SeverityAssessment,
    User,
)


def _generate_synthetic_civic_image(path: Path, kind: str) -> None:
    """Create a realistic synthetic demo photograph for seeded demonstration records."""
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 640, 420
    img = Image.new("RGB", (w, h), (78, 82, 88))
    draw = ImageDraw.Draw(img)

    # Sky / background strip
    draw.rectangle([0, 0, w, 110], fill=(176, 204, 226))
    # Road / ground asphalt texture
    draw.rectangle([0, 110, w, h], fill=(72, 76, 82))
    draw.line([0, 260, w, 260], fill=(225, 225, 210), width=4)

    if kind == "pothole":
        draw.ellipse([210, 200, 430, 340], fill=(32, 34, 38), outline=(105, 98, 92), width=6)
        draw.ellipse([245, 225, 395, 315], fill=(22, 23, 27))
    elif kind == "waterlogging":
        draw.polygon([(60, 210), (580, 215), (610, 390), (40, 390)], fill=(45, 95, 145))
        draw.ellipse([150, 250, 480, 330], outline=(140, 195, 235), width=3)
    elif kind == "open_or_damaged_manhole":
        draw.ellipse([245, 215, 395, 345], fill=(18, 18, 22), outline=(130, 125, 120), width=8)
        draw.arc([230, 205, 410, 355], start=20, end=210, fill=(165, 95, 65), width=5)
    elif kind == "garbage_accumulation":
        for x, y, r, col in [
            (220, 260, 45, (145, 110, 72)),
            (285, 245, 55, (185, 145, 85)),
            (355, 270, 50, (92, 130, 78)),
            (310, 290, 48, (165, 82, 65)),
        ]:
            draw.ellipse([x - r, y - r, x + r, y + r], fill=col)
    elif kind == "broken_streetlight":
        draw.rectangle([308, 60, 326, 360], fill=(95, 100, 108))
        draw.line([317, 70, 420, 110], fill=(95, 100, 108), width=8)
        draw.rectangle([400, 100, 445, 125], fill=(55, 58, 64))
    else:
        draw.line([(160, 180), (290, 260), (460, 330)], fill=(26, 26, 28), width=7)
        draw.line([(290, 260), (350, 355)], fill=(26, 26, 28), width=5)

    img.save(path, format="JPEG", quality=88)


def seed_demo_complaints(db: Session) -> int:
    """
    Populate clearly marked synthetic demonstration complaints (`is_demo_data=True`)
    if the database currently has zero complaints.
    """
    if db.query(Complaint).count() > 0:
        return 0

    citizen = db.query(User).filter(User.email == "citizen@civicvision.in").first()
    authority = db.query(User).filter(User.email == "authority@civicvision.in").first()
    officers = db.query(FieldOfficer).all()
    depts = {d.code: d for d in db.query(Department).all()}

    if not citizen or not authority or not depts:
        return 0

    officer_by_dept: Dict[int, FieldOfficer] = {o.department_id: o for o in officers}
    storage_dir = settings.storage_path
    now = datetime.now(timezone.utc)

    samples: List[dict] = [
        {
            "code": "CV-2026-00101",
            "category": "pothole",
            "dept": "ROAD",
            "severity": "CRITICAL",
            "score": 88.4,
            "conf": 0.91,
            "lat": 12.9716,
            "lng": 77.5946,
            "address": "MG Road Near Anil Kumble Circle, Bengaluru",
            "ward": "Ward 111 - Shanthala Nagar",
            "loc_type": "highway_arterial",
            "status": "IN_PROGRESS",
            "days_ago": 10,
            "desc": "Deep crater pothole in left arterial lane causing severe two-wheeler braking hazards.",
        },
        {
            "code": "CV-2026-00102",
            "category": "open_or_damaged_manhole",
            "dept": "DRAIN",
            "severity": "CRITICAL",
            "score": 92.1,
            "conf": 0.89,
            "lat": 12.9752,
            "lng": 77.6045,
            "address": "Brigade Road Junction, Bengaluru",
            "ward": "Ward 111 - Shanthala Nagar",
            "loc_type": "intersection",
            "status": "ASSIGNED",
            "days_ago": 8,
            "desc": "Sunken and cracked manhole cover right at pedestrian crossing.",
        },
        {
            "code": "CV-2026-00103",
            "category": "waterlogging",
            "dept": "DRAIN",
            "severity": "HIGH",
            "score": 74.5,
            "conf": 0.84,
            "lat": 12.9668,
            "lng": 77.5872,
            "address": "Corporation Circle Underpass, Bengaluru",
            "ward": "Ward 109 - Chickpet",
            "loc_type": "highway_arterial",
            "status": "UNDER_REVIEW",
            "days_ago": 9,
            "desc": "Standing stormwater covering two lanes after evening showers.",
        },
        {
            "code": "CV-2026-00104",
            "category": "garbage_accumulation",
            "dept": "WASTE",
            "severity": "MEDIUM",
            "score": 52.0,
            "conf": 0.82,
            "lat": 12.9784,
            "lng": 77.6408,
            "address": "100 Feet Road, Indiranagar",
            "ward": "Ward 80 - Hoysala Nagar",
            "loc_type": "commercial_hub",
            "status": "RESOLVED",
            "days_ago": 14,
            "desc": "Uncollected mixed solid waste pile beside public footpath.",
        },
        {
            "code": "CV-2026-00105",
            "category": "broken_streetlight",
            "dept": "ELEC",
            "severity": "HIGH",
            "score": 68.0,
            "conf": 0.79,
            "lat": 12.9612,
            "lng": 77.6012,
            "address": "Richmond Road Bus Stop, Bengaluru",
            "ward": "Ward 117 - Shanthi Nagar",
            "loc_type": "school_hospital_zone",
            "status": "VERIFIED",
            "days_ago": 4,
            "desc": "Three consecutive LED streetlight poles non-operational near hospital gate.",
        },
        {
            "code": "CV-2026-00106",
            "category": "road_crack",
            "dept": "ROAD",
            "severity": "HIGH",
            "score": 64.2,
            "conf": 0.77,
            "lat": 12.9730,
            "lng": 77.5960,
            "address": "Church Street East End, Bengaluru",
            "ward": "Ward 111 - Shanthala Nagar",
            "loc_type": "commercial_hub",
            "status": "AI_ANALYZED",
            "days_ago": 11,
            "desc": "Extensive alligator cracking spanning 4 meters across carriageway.",
        },
        {
            "code": "CV-2026-00107",
            "category": "pothole",
            "dept": "ROAD",
            "severity": "MEDIUM",
            "score": 49.5,
            "conf": 0.86,
            "lat": 12.9352,
            "lng": 77.6245,
            "address": "Koramangala 80 Feet Road",
            "ward": "Ward 151 - Koramangala",
            "loc_type": "urban_road",
            "status": "CLOSED",
            "days_ago": 18,
            "desc": "Medium pothole near signal junction repaired and verified.",
        },
        {
            "code": "CV-2026-00108",
            "category": "blocked_drainage",
            "dept": "DRAIN",
            "severity": "HIGH",
            "score": 71.8,
            "conf": 0.81,
            "lat": 12.9721,
            "lng": 77.5951,
            "address": "St. Marks Road Storm Drain",
            "ward": "Ward 111 - Shanthala Nagar",
            "loc_type": "urban_road",
            "status": "SUBMITTED",
            "days_ago": 2,
            "desc": "Stormwater inlet choked with plastic debris and silt.",
        },
    ]

    created_count = 0
    for idx, item in enumerate(samples):
        created_ts = now - timedelta(days=item["days_ago"])
        dept = depts[item["dept"]]
        officer = officer_by_dept.get(dept.id) if item["status"] in {"ASSIGNED", "IN_PROGRESS", "RESOLVED", "CLOSED"} else None

        img_rel = f"uploads/demo_{item['code'].lower()}.jpg"
        img_abs = storage_dir / img_rel
        _generate_synthetic_civic_image(img_abs, item["category"])

        with Image.open(img_abs) as pil_img:
            emb = compute_visual_embedding(pil_img)

        det_box = DetectionBox(
            detected_class=item["category"],
            confidence=item["conf"],
            bbox_x1=0.28,
            bbox_y1=0.42,
            bbox_x2=0.72,
            bbox_y2=0.84,
            area_ratio=0.1848,
            metadata={"source": "demo_seed"},
        )
        annotated_rel = render_annotated_image(img_abs, [det_box], storage_dir / "annotated", is_demo_mode=True)

        resolved_ts = (created_ts + timedelta(hours=30)) if item["status"] in {"RESOLVED", "CLOSED"} else None

        comp = Complaint(
            complaint_code=item["code"],
            citizen_id=citizen.id,
            category=item["category"],
            ai_predicted_category=item["category"],
            title=f"{item['category'].replace('_', ' ').title()} - {item['ward']}",
            description=item["desc"],
            latitude=item["lat"],
            longitude=item["lng"],
            address=item["address"],
            ward_area=item["ward"],
            location_type=item["loc_type"],
            severity=item["severity"],
            ai_confidence=item["conf"],
            priority_score=item["score"],
            department_id=dept.id,
            assigned_officer_id=officer.id if officer else None,
            status=item["status"],
            authority_remarks="Demo inspection record seeded for SIH evaluation." if item["status"] != "SUBMITTED" else None,
            ai_summary_report={
                "detected_issue": item["category"].replace("_", " ").title(),
                "detection_confidence": item["conf"],
                "estimated_severity": item["severity"],
                "severity_score": item["score"],
                "recommended_department": dept.name,
                "is_demo_mode": True,
                "llm_explanation": f"[Synthetic Demo Record] Detected {item['category'].replace('_', ' ')} with {item['severity']} severity.",
            },
            support_count=1 + (idx % 4),
            is_demo_data=True,
            created_at=created_ts,
            updated_at=resolved_ts or (created_ts + timedelta(hours=4)),
            resolved_at=resolved_ts,
        )
        db.add(comp)
        db.flush()

        c_img = ComplaintImage(
            complaint_id=comp.id,
            image_type="ORIGINAL",
            file_path=img_rel,
            annotated_path=annotated_rel,
            mime_type="image/jpeg",
            file_size_bytes=img_abs.stat().st_size,
            sha256_hash=f"demo-{item['code']}",
            embedding_json=emb,
            uploaded_by=citizen.id,
            created_at=created_ts,
        )
        db.add(c_img)
        db.flush()

        db.add(
            AIDetection(
                complaint_id=comp.id,
                image_id=c_img.id,
                model_name="CivicVision Demo CV Analyzer",
                model_version="1.0.0-demo",
                is_demo_mode=True,
                detected_class=item["category"],
                confidence=item["conf"],
                bbox_x1=det_box.bbox_x1,
                bbox_y1=det_box.bbox_y1,
                bbox_x2=det_box.bbox_x2,
                bbox_y2=det_box.bbox_y2,
                area_ratio=det_box.area_ratio,
                created_at=created_ts,
            )
        )
        db.add(
            SeverityAssessment(
                complaint_id=comp.id,
                severity_level=item["severity"],
                score=item["score"],
                defect_size_score=22.5,
                confidence_factor=1.02,
                defect_count=1,
                location_risk_factor=1.15,
                traffic_obstruction_risk=15.0,
                reasoning=[f"Synthetic demonstration assessment ({item['severity']}, score {item['score']}/100)."],
                model_type="rule_based_v1",
                created_at=created_ts,
            )
        )

        # Lifecycle trail
        trail = ["SUBMITTED", "AI_ANALYZED"]
        if item["status"] not in trail:
            for st in ["UNDER_REVIEW", "VERIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "CLOSED"]:
                trail.append(st)
                if st == item["status"]:
                    break

        prev = None
        for step_idx, st in enumerate(trail):
            db.add(
                ComplaintStatusHistory(
                    complaint_id=comp.id,
                    previous_status=prev,
                    new_status=st,
                    changed_by=citizen.id if st in {"SUBMITTED", "AI_ANALYZED"} else authority.id,
                    remarks=f"Status updated to {st} (demo seed)",
                    created_at=created_ts + timedelta(hours=step_idx * 3),
                )
            )
            prev = st

        if officer:
            db.add(
                ComplaintAssignment(
                    complaint_id=comp.id,
                    department_id=dept.id,
                    field_officer_id=officer.id,
                    assigned_by=authority.id,
                    notes="Demo field dispatch assignment",
                    assigned_at=created_ts + timedelta(hours=6),
                    completed_at=resolved_ts,
                    is_active=item["status"] not in {"RESOLVED", "CLOSED"},
                )
            )

        if item["status"] in {"RESOLVED", "CLOSED"}:
            db.add(
                CitizenFeedback(
                    complaint_id=comp.id,
                    citizen_id=citizen.id,
                    rating=5 if item["status"] == "CLOSED" else 4,
                    comment="Quick resolution and clean repair work.",
                    issue_resolved_confirmed=True,
                    created_at=(resolved_ts or now) + timedelta(hours=2),
                )
            )

        created_count += 1

    db.add(
        Notification(
            user_id=citizen.id,
            event_type="SYSTEM_WELCOME",
            title="Welcome to CivicVision AI",
            message="Your account is active. Submit civic infrastructure photos to track repairs in real time.",
            channel="IN_APP",
            is_read=False,
        )
    )
    db.commit()
    return created_count
