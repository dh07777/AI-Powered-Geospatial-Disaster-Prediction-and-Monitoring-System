from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, get_current_user, require_roles
from backend.core.config import get_settings
from backend.core.logging import request_id_ctx
from backend.core.security import create_access_token, verify_password
from backend.db.session import get_db
from backend.models.entities import AuditLog, User
from backend.schemas.common import LoginRequest, TokenResponse, UserOut
from backend.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        record_audit_log(
            db,
            action="auth.login_failed",
            username=payload.username,
            resource_type="user",
            request_id=request_id_ctx.get("-"),
            ip_address=get_client_ip(request),
            status_code=401,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    role_name = user.role.name if user.role else "viewer"
    settings = get_settings()
    token = create_access_token(subject=user.username, role=role_name, user_id=user.id)

    record_audit_log(
        db,
        action="auth.login_success",
        username=user.username,
        user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
        status_code=200,
    )

    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserOut(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=role_name,
            is_active=user.is_active,
            created_at=user.created_at,
        ),
    )


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "viewer",
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 50,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": l.id,
            "username": l.username,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "request_id": l.request_id,
            "ip_address": l.ip_address,
            "status_code": l.status_code,
            "details": l.details_json,
            "created_at": l.created_at,
        }
        for l in logs
    ]
