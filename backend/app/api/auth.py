from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, rate_limit_auth
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.session import get_db
from app.models import AuditLog, Role, User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserSummary,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=user.role.name if user.role else "citizen",
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        field_officer_id=user.field_officer_profile.id if user.field_officer_profile else None,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def _record_audit(
    db: Session,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    details: dict,
    request: Request | None = None,
) -> None:
    ip = request.client.host if request and request.client else None
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details,
            ip_address=ip,
        )
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def register_citizen(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    citizen_role = db.query(Role).filter(Role.name == "citizen").first()
    if not citizen_role:
        raise HTTPException(status_code=500, detail="System roles not initialized.")

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role_id=citizen_role.id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()

    _record_audit(
        db,
        user_id=user.id,
        action="USER_REGISTERED",
        entity_type="user",
        entity_id=str(user.id),
        details={"role": "citizen"},
        request=request,
    )
    db.commit()

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.department), joinedload(User.field_officer_profile))
        .filter(User.id == user.id)
        .first()
    )
    token = create_access_token(subject=str(user.id), role="citizen")
    return AuthResponse(access_token=token, user=_serialize_user(user))


@router.post("/login", response_model=AuthResponse, dependencies=[Depends(rate_limit_auth)])
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.department), joinedload(User.field_officer_profile))
        .filter(User.email == normalized_email)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        _record_audit(
            db,
            user_id=user.id if user else None,
            action="LOGIN_FAILED",
            entity_type="user",
            entity_id=normalized_email,
            details={"reason": "invalid_credentials"},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Please contact an administrator.",
        )

    role_name = user.role.name if user.role else "citizen"
    token = create_access_token(subject=str(user.id), role=role_name)
    _record_audit(
        db,
        user_id=user.id,
        action="LOGIN_SUCCESS",
        entity_type="user",
        entity_id=str(user.id),
        details={"role": role_name},
        request=request,
    )
    db.commit()
    return AuthResponse(access_token=token, user=_serialize_user(user))


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.post("/logout")
def logout(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _record_audit(
        db,
        user_id=current_user.id,
        action="LOGOUT",
        entity_type="user",
        entity_id=str(current_user.id),
        details={},
        request=request,
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.post("/forgot-password", dependencies=[Depends(rate_limit_auth)])
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    dev_reset_token = None
    if user:
        raw_token, token_hash = generate_reset_token()
        user.reset_token_hash = token_hash
        user.reset_token_expires = datetime.now(timezone.utc) + timedelta(minutes=30)
        _record_audit(
            db,
            user_id=user.id,
            action="PASSWORD_RESET_REQUESTED",
            entity_type="user",
            entity_id=str(user.id),
            details={},
            request=request,
        )
        db.commit()
        dev_reset_token = raw_token

    response = {
        "message": "If an account exists for that email, a password reset link has been generated.",
    }
    # In local development/SIH demo without SMTP configured, return token in dev mode for testing
    from app.core.config import settings

    if settings.APP_ENV == "development" and dev_reset_token:
        response["dev_reset_token"] = dev_reset_token
    return response


@router.post("/reset-password", dependencies=[Depends(rate_limit_auth)])
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.token)
    now = datetime.now(timezone.utc)
    user = db.query(User).filter(User.reset_token_hash == token_hash).first()
    if not user or not user.reset_token_expires:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    expires = user.reset_token_expires
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=400, detail="Reset token has expired.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires = None
    _record_audit(
        db,
        user_id=user.id,
        action="PASSWORD_RESET_COMPLETED",
        entity_type="user",
        entity_id=str(user.id),
        details={},
        request=request,
    )
    db.commit()
    return {"message": "Password has been reset successfully."}
