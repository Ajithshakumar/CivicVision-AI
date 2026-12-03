from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.session import Base, SessionLocal, engine
from app.models import (
    ComplaintCategory,
    Department,
    FieldOfficer,
    Role,
    SystemSetting,
    User,
)

DEFAULT_ROLES = [
    ("citizen", "Citizen reporter", ["complaints:create", "complaints:read_own", "feedback:create"]),
    (
        "authority",
        "Municipal Department Officer",
        ["complaints:read_all", "complaints:verify", "complaints:assign", "complaints:update_status", "analytics:read"],
    ),
    (
        "field_officer",
        "Municipal Field Engineer / Technician",
        ["complaints:read_assigned", "complaints:upload_repair_evidence", "complaints:update_work_status"],
    ),
    (
        "admin",
        "System Administrator",
        ["*"],
    ),
]

DEFAULT_DEPARTMENTS = [
    ("Road Maintenance", "ROAD", "Potholes, road cracks, surface damage, and pavement repairs", "roads@civicvision.gov.in", 48),
    ("Drainage and Sanitation", "DRAIN", "Blocked storm drains, waterlogging, and open/damaged manholes", "drainage@civicvision.gov.in", 24),
    ("Electrical Maintenance", "ELEC", "Broken streetlights, damaged poles, and dark-zone hazards", "electrical@civicvision.gov.in", 24),
    ("Waste Management", "WASTE", "Overflowing garbage bins and illegal waste accumulation", "sanitation@civicvision.gov.in", 24),
    ("Public Infrastructure", "INFRA", "Footpaths, civic structures, and public utility damage", "infra@civicvision.gov.in", 72),
    ("Traffic and Road Safety", "TRAFFIC", "Damaged road signs, signals, dividers, and safety hazards", "traffic@civicvision.gov.in", 24),
]

DEFAULT_CATEGORIES = [
    ("pothole", "Potholes", "ROAD", 1.35, "Cavities or depressions in the carriageway posing vehicle or pedestrian risk."),
    ("road_crack", "Road Cracks", "ROAD", 1.0, "Longitudinal, transverse, or alligator cracking on asphalt/concrete surfaces."),
    ("damaged_road_surface", "Damaged Road Surfaces", "ROAD", 1.25, "Spalling, rutting, eroded pavement, or uneven road patches."),
    ("broken_streetlight", "Broken Streetlights", "ELEC", 1.15, "Non-functional, flickering, tilted, or damaged street lighting fixtures."),
    ("overflowing_garbage_bin", "Overflowing Garbage Bins", "WASTE", 1.10, "Municipal waste receptacles spilling over onto sidewalks or roads."),
    ("garbage_accumulation", "Garbage Accumulation", "WASTE", 1.15, "Uncollected solid waste heaps or illegal dumping on public land."),
    ("open_or_damaged_manhole", "Open or Damaged Manholes", "DRAIN", 1.60, "Missing, broken, or sunken manhole covers creating severe fall/traffic hazards."),
    ("blocked_drainage", "Blocked Drainage Systems", "DRAIN", 1.30, "Clogged storm drains, culverts, or roadside gutters preventing runoff."),
    ("waterlogging", "Waterlogging", "DRAIN", 1.40, "Standing rainwater or sewage flooding roads and pedestrian walkways."),
    ("damaged_road_sign", "Damaged Road Signs", "TRAFFIC", 1.20, "Bent, faded, obscured, or fallen traffic and warning signage."),
]

DEFAULT_SETTINGS = {
    "severity_thresholds": {
        "LOW": [0, 35],
        "MEDIUM": [35, 60],
        "HIGH": [60, 82],
        "CRITICAL": [82, 100],
    },
    "duplicate_detection": {
        "radius_meters": 120,
        "lookback_days": 30,
        "image_similarity_threshold": 0.72,
    },
    "ai_model": {
        "confidence_threshold": 0.30,
        "prefer_yolo_if_available": True,
        "allow_demo_fallback": True,
        "llm_explanations_enabled": True,
    },
    "notifications": {
        "in_app_enabled": True,
        "email_enabled": False,
        "sms_enabled": False,
    },
}


def seed_core_data(db: Session) -> None:
    # 1. Roles
    role_map: dict[str, Role] = {}
    for name, desc, perms in DEFAULT_ROLES:
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(name=name, description=desc, permissions_json=perms)
            db.add(role)
            db.flush()
        role_map[name] = role

    # 2. Departments
    dept_map: dict[str, Department] = {}
    for name, code, desc, email, sla in DEFAULT_DEPARTMENTS:
        dept = db.query(Department).filter(Department.code == code).first()
        if not dept:
            dept = Department(name=name, code=code, description=desc, email=email, sla_hours=sla, is_active=True)
            db.add(dept)
            db.flush()
        dept_map[code] = dept

    # 3. Categories
    for slug, name, dept_code, weight, desc in DEFAULT_CATEGORIES:
        cat = db.query(ComplaintCategory).filter(ComplaintCategory.slug == slug).first()
        if not cat:
            db.add(
                ComplaintCategory(
                    slug=slug,
                    name=name,
                    department_id=dept_map[dept_code].id,
                    default_severity_weight=weight,
                    description=desc,
                    is_active=True,
                )
            )

    # 4. System Settings
    for key, val in DEFAULT_SETTINGS.items():
        setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if not setting:
            db.add(SystemSetting(key=key, value_json=val))

    # 5. Demo Accounts (for SIH evaluation and role testing)
    demo_users = [
        ("Aarav Sharma", "citizen@civicvision.in", "+91-9876543210", "Citizen@123", "citizen", None),
        ("Priya Nair (Municipal Officer)", "authority@civicvision.in", "+91-9811122233", "Authority@123", "authority", "ROAD"),
        ("Vikram Patel (Field Officer)", "officer@civicvision.in", "+91-9822233344", "Officer@123", "field_officer", "ROAD"),
        ("Meera Krishnan (Drainage Officer)", "drainage.officer@civicvision.in", "+91-9833344455", "Officer@123", "field_officer", "DRAIN"),
        ("Dr. Rajesh Verma (Admin)", "admin@civicvision.in", "+91-9800011122", "Admin@123", "admin", None),
    ]

    for full_name, email, phone, raw_pw, role_name, dept_code in demo_users:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                full_name=full_name,
                email=email,
                phone=phone,
                password_hash=hash_password(raw_pw),
                role_id=role_map[role_name].id,
                department_id=dept_map[dept_code].id if dept_code else None,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.flush()

        if role_name == "field_officer":
            officer = db.query(FieldOfficer).filter(FieldOfficer.user_id == user.id).first()
            if not officer:
                badge = f"FO-{dept_code}-{user.id:03d}"
                zone = "Central Ward & MG Road" if dept_code == "ROAD" else "South Drainage Zone"
                db.add(
                    FieldOfficer(
                        user_id=user.id,
                        department_id=dept_map[dept_code].id,
                        badge_number=badge,
                        zone=zone,
                        availability_status="AVAILABLE",
                    )
                )

    db.commit()


def init_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_core_data(db)
    finally:
        db.close()
