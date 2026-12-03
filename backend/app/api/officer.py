from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.complaints import _serialize_complaint
from app.core.deps import require_roles
from app.database.session import get_db
from app.models import (
    AuditLog,
    Complaint,
    ComplaintAssignment,
    ComplaintImage,
    ComplaintStatusHistory,
    FieldOfficer,
    User,
)
from app.services.notifications import create_notification
from app.services.storage import validate_and_save_image

router = APIRouter(prefix="/api/officer", tags=["Field Officer"])


@router.get("/assignments")
def list_officer_assignments(
    status: Optional[str] = None,
    current_user: User = Depends(require_roles("field_officer", "admin")),
    db: Session = Depends(get_db),
):
    officer = db.query(FieldOfficer).filter(FieldOfficer.user_id == current_user.id).first()
    q = db.query(Complaint).options(
        joinedload(Complaint.department),
        joinedload(Complaint.images),
        joinedload(Complaint.status_history),
    )
    if (current_user.role.name if current_user.role else "") != "admin":
        if not officer:
            return []
        q = q.filter(Complaint.assigned_officer_id == officer.id)
    else:
        q = q.filter(Complaint.assigned_officer_id.isnot(None))

    if status:
        q = q.filter(Complaint.status == status)

    rows = q.order_by(desc(Complaint.priority_score), desc(Complaint.created_at)).all()
    return [_serialize_complaint(c, include_private=False) for c in rows]


@router.post("/assignments/{complaint_id}/start")
def start_field_work(
    complaint_id: int,
    request: Request,
    current_user: User = Depends(require_roles("field_officer", "admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    if (current_user.role.name if current_user.role else "") != "admin":
        officer = db.query(FieldOfficer).filter(FieldOfficer.user_id == current_user.id).first()
        if not officer or comp.assigned_officer_id != officer.id:
            raise HTTPException(status_code=403, detail="This complaint is not assigned to you.")

    prev = comp.status
    comp.status = "IN_PROGRESS"
    db.add(
        ComplaintStatusHistory(
            complaint_id=comp.id,
            previous_status=prev,
            new_status="IN_PROGRESS",
            changed_by=current_user.id,
            remarks=f"Field officer {current_user.full_name} started on-site repair work.",
        )
    )
    create_notification(
        db,
        user_id=comp.citizen_id,
        complaint_id=comp.id,
        event_type="WORK_STARTED",
        title=f"Repair Started: {comp.complaint_code}",
        message=f"Field officer {current_user.full_name} has arrived and started repair work.",
    )
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="FIELD_WORK_STARTED",
            entity_type="complaint",
            entity_id=comp.complaint_code,
            details_json={"previous": prev},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {"complaint_code": comp.complaint_code, "status": comp.status}


@router.post("/assignments/{complaint_id}/complete")
async def upload_repair_evidence_and_complete(
    complaint_id: int,
    request: Request,
    completion_remarks: str = Form(..., min_length=3),
    before_photo: Optional[UploadFile] = File(None),
    after_photo: UploadFile = File(...),
    current_user: User = Depends(require_roles("field_officer", "admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    if (current_user.role.name if current_user.role else "") != "admin":
        officer = db.query(FieldOfficer).filter(FieldOfficer.user_id == current_user.id).first()
        if not officer or comp.assigned_officer_id != officer.id:
            raise HTTPException(status_code=403, detail="This complaint is not assigned to you.")

    if before_photo and before_photo.filename:
        b_rel, b_mime, b_size, b_hash, _ = await validate_and_save_image(before_photo, subfolder="repairs")
        db.add(
            ComplaintImage(
                complaint_id=comp.id,
                image_type="BEFORE_REPAIR",
                file_path=b_rel,
                mime_type=b_mime,
                file_size_bytes=b_size,
                sha256_hash=b_hash,
                uploaded_by=current_user.id,
            )
        )

    a_rel, a_mime, a_size, a_hash, _ = await validate_and_save_image(after_photo, subfolder="repairs")
    db.add(
        ComplaintImage(
            complaint_id=comp.id,
            image_type="AFTER_REPAIR",
            file_path=a_rel,
            mime_type=a_mime,
            file_size_bytes=a_size,
            sha256_hash=a_hash,
            uploaded_by=current_user.id,
        )
    )

    now = datetime.now(timezone.utc)
    # Mark active assignment completed; keep status IN_PROGRESS with completion remarks so authority verifies evidence before RESOLVED
    active_assign = (
        db.query(ComplaintAssignment)
        .filter(ComplaintAssignment.complaint_id == comp.id, ComplaintAssignment.is_active.is_(True))
        .first()
    )
    if active_assign:
        active_assign.completed_at = now
        active_assign.notes = completion_remarks.strip()

    prev = comp.status
    if comp.status == "ASSIGNED":
        comp.status = "IN_PROGRESS"
    comp.authority_remarks = f"Field Completion Submitted ({now.strftime('%Y-%m-%d %H:%M UTC')}): {completion_remarks.strip()}"
    comp.updated_at = now

    db.add(
        ComplaintStatusHistory(
            complaint_id=comp.id,
            previous_status=prev,
            new_status=comp.status,
            changed_by=current_user.id,
            remarks=f"Repair evidence uploaded by {current_user.full_name} (awaiting authority verification): {completion_remarks.strip()}",
        )
    )

    # Notify municipal authorities in that department
    auth_users = db.query(User).join(User.role).filter(User.role.has(name="authority")).all()
    for au in auth_users:
        create_notification(
            db,
            user_id=au.id,
            complaint_id=comp.id,
            event_type="REPAIR_EVIDENCE_UPLOADED",
            title=f"Verify Repair Evidence: {comp.complaint_code}",
            message=f"{current_user.full_name} uploaded after-repair photos for {comp.complaint_code}. Ready for resolution review.",
        )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="REPAIR_EVIDENCE_UPLOADED",
            entity_type="complaint",
            entity_id=comp.complaint_code,
            details_json={"remarks": completion_remarks},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {
        "complaint_code": comp.complaint_code,
        "status": comp.status,
        "after_photo_url": f"/api/files/{a_rel}",
        "message": "Repair evidence uploaded and sent to Municipal Authority for final verification.",
    }
