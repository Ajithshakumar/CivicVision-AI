from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=True)
    permissions_json = Column(JSON, default=list)

    users = relationship("User", back_populates="role")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    code = Column(String(30), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    email = Column(String(150), nullable=True)
    sla_hours = Column(Integer, default=48, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    users = relationship("User", back_populates="department")
    field_officers = relationship("FieldOfficer", back_populates="department")
    categories = relationship("ComplaintCategory", back_populates="department")
    complaints = relationship("Complaint", back_populates="department")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, nullable=False, index=True)
    phone = Column(String(30), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=True, nullable=False)
    reset_token_hash = Column(String(128), nullable=True)
    reset_token_expires = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    role = relationship("Role", back_populates="users")
    department = relationship("Department", back_populates="users")
    field_officer_profile = relationship("FieldOfficer", back_populates="user", uselist=False)
    complaints = relationship("Complaint", back_populates="citizen", foreign_keys="Complaint.citizen_id")
    notifications = relationship("Notification", back_populates="user")


class FieldOfficer(Base):
    __tablename__ = "field_officers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    badge_number = Column(String(50), unique=True, nullable=False)
    zone = Column(String(100), nullable=True)
    availability_status = Column(String(30), default="AVAILABLE", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="field_officer_profile")
    department = relationship("Department", back_populates="field_officers")
    assigned_complaints = relationship("Complaint", back_populates="assigned_officer")


class ComplaintCategory(Base):
    __tablename__ = "complaint_categories"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    default_severity_weight = Column(Float, default=1.0, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    department = relationship("Department", back_populates="categories")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value_json = Column(JSON, nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_status_severity", "status", "severity"),
        Index("ix_complaints_lat_lng", "latitude", "longitude"),
        Index("ix_complaints_created_at", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    complaint_code = Column(String(32), unique=True, nullable=False, index=True)
    citizen_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    category = Column(String(80), nullable=False, index=True)
    ai_predicted_category = Column(String(80), nullable=True)
    user_corrected_category = Column(String(80), nullable=True)
    title = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    address = Column(String(300), nullable=True)
    ward_area = Column(String(120), nullable=True, index=True)
    location_type = Column(String(60), default="urban_road", nullable=False)
    severity = Column(String(20), default="MEDIUM", nullable=False, index=True)
    ai_confidence = Column(Float, default=0.0, nullable=False)
    priority_score = Column(Float, default=50.0, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    assigned_officer_id = Column(Integer, ForeignKey("field_officers.id"), nullable=True, index=True)
    status = Column(String(30), default="SUBMITTED", nullable=False, index=True)
    authority_remarks = Column(Text, nullable=True)
    ai_summary_report = Column(JSON, nullable=True)
    support_count = Column(Integer, default=1, nullable=False)
    is_demo_data = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    citizen = relationship("User", back_populates="complaints", foreign_keys=[citizen_id])
    department = relationship("Department", back_populates="complaints")
    assigned_officer = relationship("FieldOfficer", back_populates="assigned_complaints")
    images = relationship("ComplaintImage", back_populates="complaint", cascade="all, delete-orphan")
    detections = relationship("AIDetection", back_populates="complaint", cascade="all, delete-orphan")
    severity_assessments = relationship(
        "SeverityAssessment", back_populates="complaint", cascade="all, delete-orphan"
    )
    assignments = relationship(
        "ComplaintAssignment", back_populates="complaint", cascade="all, delete-orphan"
    )
    status_history = relationship(
        "ComplaintStatusHistory",
        back_populates="complaint",
        order_by="ComplaintStatusHistory.created_at",
        cascade="all, delete-orphan",
    )
    feedback = relationship("CitizenFeedback", back_populates="complaint", cascade="all, delete-orphan")


class ComplaintImage(Base):
    __tablename__ = "complaint_images"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    image_type = Column(String(30), default="ORIGINAL", nullable=False)
    file_path = Column(String(400), nullable=False)
    annotated_path = Column(String(400), nullable=True)
    mime_type = Column(String(60), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    embedding_json = Column(JSON, nullable=True)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="images")


class AIDetection(Base):
    __tablename__ = "ai_detections"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    image_id = Column(Integer, ForeignKey("complaint_images.id"), nullable=True)
    model_name = Column(String(120), nullable=False)
    model_version = Column(String(50), nullable=False)
    is_demo_mode = Column(Boolean, default=True, nullable=False)
    detected_class = Column(String(80), nullable=False)
    confidence = Column(Float, nullable=False)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    area_ratio = Column(Float, default=0.0, nullable=False)
    raw_metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="detections")


class SeverityAssessment(Base):
    __tablename__ = "severity_assessments"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    severity_level = Column(String(20), nullable=False)
    score = Column(Float, nullable=False)
    defect_size_score = Column(Float, nullable=False)
    confidence_factor = Column(Float, nullable=False)
    defect_count = Column(Integer, default=1, nullable=False)
    location_risk_factor = Column(Float, nullable=False)
    traffic_obstruction_risk = Column(Float, nullable=False)
    reasoning = Column(JSON, nullable=False)
    model_type = Column(String(50), default="rule_based_v1", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="severity_assessments")


class ComplaintAssignment(Base):
    __tablename__ = "complaint_assignments"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    field_officer_id = Column(Integer, ForeignKey("field_officers.id"), nullable=True)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    notes = Column(Text, nullable=True)
    assigned_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    complaint = relationship("Complaint", back_populates="assignments")


class ComplaintStatusHistory(Base):
    __tablename__ = "complaint_status_history"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    previous_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="status_history")


class DuplicateComplaint(Base):
    __tablename__ = "duplicate_complaints"

    id = Column(Integer, primary_key=True, index=True)
    source_complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=True, index=True)
    matched_complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    distance_meters = Column(Float, nullable=False)
    image_similarity = Column(Float, default=0.0, nullable=False)
    category_match = Column(Boolean, default=True, nullable=False)
    time_diff_hours = Column(Float, default=0.0, nullable=False)
    combined_score = Column(Float, default=0.0, nullable=False)
    citizen_action = Column(String(40), default="CONFIRMED_NEW", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ComplaintSupporter(Base):
    __tablename__ = "complaint_supporters"
    __table_args__ = (UniqueConstraint("complaint_id", "user_id", name="uq_complaint_supporter"),)

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=True)
    event_type = Column(String(60), nullable=False)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    channel = Column(String(20), default="IN_APP", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="notifications")


class CitizenFeedback(Base):
    __tablename__ = "citizen_feedback"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    citizen_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    issue_resolved_confirmed = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="feedback")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(60), nullable=False)
    entity_id = Column(String(64), nullable=True)
    details_json = Column(JSON, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
