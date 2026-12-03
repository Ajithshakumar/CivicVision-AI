from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_roles
from app.core.security import hash_password
from app.database.session import get_db
from app.models import (
    AuditLog,
    Complaint,
    ComplaintCategory,
    Department,
    FieldOfficer,
    Role,
    SystemSetting,
    User,
)

router = APIRouter(prefix="/api/admin", tags=["Administration"])


class CreateUserRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=128)
    role_name: str
    department_id: Optional[int] = None
    badge_number: Optional[str] = None
    zone: Optional[str] = None


class UpdateUserRequest(BaseModel):
    is_active: Optional[bool] = None
    role_name: Optional[str] = None
    department_id: Optional[int] = None


class DepartmentRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=30)
    description: Optional[str] = None
    email: Optional[str] = None
    sla_hours: int = Field(48, ge=1, le=720)
    is_active: bool = True


class CategoryRequest(BaseModel):
    slug: str = Field(..., min_length=2, max_length=80)
    name: str = Field(..., min_length=2, max_length=120)
    department_id: Optional[int] = None
    default_severity_weight: float = Field(1.0, ge=0.1, le=3.0)
    description: Optional[str] = None
    is_active: bool = True


class UpdateSettingRequest(BaseModel):
    key: str
    value_json: Dict[str, Any]


@router.get("/overview")
def admin_overview(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return {
        "users_count": db.query(func.count(User.id)).scalar() or 0,
        "departments_count": db.query(func.count(Department.id)).scalar() or 0,
        "officers_count": db.query(func.count(FieldOfficer.id)).scalar() or 0,
        "categories_count": db.query(func.count(ComplaintCategory.id)).scalar() or 0,
        "complaints_count": db.query(func.count(Complaint.id)).scalar() or 0,
        "audit_logs_count": db.query(func.count(AuditLog.id)).scalar() or 0,
    }


@router.get("/users")
def list_users(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.department), joinedload(User.field_officer_profile))
        .order_by(User.id)
        .all()
    )
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "phone": u.phone,
            "role": u.role.name if u.role else "citizen",
            "department_id": u.department_id,
            "department_name": u.department.name if u.department else None,
            "is_active": u.is_active,
            "badge_number": u.field_officer_profile.badge_number if u.field_officer_profile else None,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.post("/users", status_code=201)
def create_user(
    payload: CreateUserRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email already registered.")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role_name}'.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        department_id=payload.department_id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()

    if role.name == "field_officer":
        if not payload.department_id:
            raise HTTPException(status_code=400, detail="department_id is required for field officers.")
        badge = payload.badge_number or f"FO-{user.id:04d}"
        db.add(
            FieldOfficer(
                user_id=user.id,
                department_id=payload.department_id,
                badge_number=badge,
                zone=payload.zone or "City General",
            )
        )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="ADMIN_USER_CREATED",
            entity_type="user",
            entity_id=str(user.id),
            details_json={"email": email, "role": role.name},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {"id": user.id, "email": user.email, "role": role.name}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.role_name is not None:
        role = db.query(Role).filter(Role.name == payload.role_name).first()
        if not role:
            raise HTTPException(status_code=400, detail="Invalid role name.")
        user.role_id = role.id
    if payload.department_id is not None:
        user.department_id = payload.department_id
    db.commit()
    return {"message": "User updated."}


@router.get("/departments")
def list_departments(
    current_user: User = Depends(require_roles("admin", "authority")),
    db: Session = Depends(get_db),
):
    return db.query(Department).order_by(Department.id).all()


@router.post("/departments", status_code=201)
def create_department(
    payload: DepartmentRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(Department).filter((Department.code == code) | (Department.name == payload.name.strip())).first():
        raise HTTPException(status_code=409, detail="Department with this name or code already exists.")
    dept = Department(
        name=payload.name.strip(),
        code=code,
        description=payload.description,
        email=payload.email,
        sla_hours=payload.sla_hours,
        is_active=payload.is_active,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.put("/departments/{dept_id}")
def update_department(
    dept_id: int,
    payload: DepartmentRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")
    dept.name = payload.name.strip()
    dept.code = payload.code.strip().upper()
    dept.description = payload.description
    dept.email = payload.email
    dept.sla_hours = payload.sla_hours
    dept.is_active = payload.is_active
    db.commit()
    return dept


@router.get("/categories")
def admin_list_categories(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return db.query(ComplaintCategory).order_by(ComplaintCategory.id).all()


@router.post("/categories", status_code=201)
def create_category(
    payload: CategoryRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    slug = payload.slug.strip().lower().replace(" ", "_")
    if db.query(ComplaintCategory).filter(ComplaintCategory.slug == slug).first():
        raise HTTPException(status_code=409, detail="Category slug already exists.")
    cat = ComplaintCategory(
        slug=slug,
        name=payload.name.strip(),
        department_id=payload.department_id,
        default_severity_weight=payload.default_severity_weight,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.get("/settings")
def get_settings(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(SystemSetting).all()
    return {r.key: r.value_json for r in rows}


@router.put("/settings")
def update_setting(
    payload: UpdateSettingRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    row = db.query(SystemSetting).filter(SystemSetting.key == payload.key).first()
    if row:
        row.value_json = payload.value_json
        row.updated_by = current_user.id
    else:
        row = SystemSetting(key=payload.key, value_json=payload.value_json, updated_by=current_user.id)
        db.add(row)

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="SETTING_UPDATED",
            entity_type="system_setting",
            entity_id=payload.key,
            details_json=payload.value_json,
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    return {"key": row.key, "value_json": row.value_json}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details_json,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
