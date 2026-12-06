from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, get_current_user_optional, require_roles
from backend.core.logging import request_id_ctx
from backend.db.session import get_db
from backend.models.entities import Alert, User
from backend.schemas.common import AlertActionRequest, AlertOut, PaginatedResponse
from backend.services.alert_service import (
    NOTICE_CLASSIFICATION,
    NOTICE_DISCLAIMER,
    acknowledge_alert,
    resolve_alert,
)
from backend.services.audit_service import record_audit_log

router = APIRouter(prefix="/alerts", tags=["Alert Management"])


@router.get("", response_model=PaginatedResponse[AlertOut])
def list_alerts(
    status: str | None = None,
    severity: str | None = None,
    hazard_type: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Alert)
    if status:
        q = q.filter(Alert.status == status)
    if severity:
        q = q.filter(Alert.severity == severity)
    if hazard_type:
        q = q.filter(Alert.hazard_type == hazard_type)

    q = q.order_by(desc(Alert.created_at))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[AlertOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/meta")
def alert_metadata(db: Session = Depends(get_db)):
    return {
        "notice_classification": NOTICE_CLASSIFICATION,
        "disclaimer": NOTICE_DISCLAIMER.strip(),
        "counts": {
            "active": db.query(Alert).filter(Alert.status == "active").count(),
            "acknowledged": db.query(Alert).filter(Alert.status == "acknowledged").count(),
            "resolved": db.query(Alert).filter(Alert.status == "resolved").count(),
            "critical_active": db.query(Alert)
            .filter(Alert.status == "active", Alert.severity == "critical")
            .count(),
        },
    }


@router.post("/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge(
    alert_id: int,
    request: Request,
    user: User = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    updated = acknowledge_alert(db, alert, username=user.username)
    record_audit_log(
        db,
        action="alerts.acknowledge",
        username=user.username,
        user_id=user.id,
        resource_type="alert",
        resource_id=str(alert.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
    )
    return AlertOut.model_validate(updated)


@router.post("/{alert_id}/resolve", response_model=AlertOut)
def resolve(
    alert_id: int,
    payload: AlertActionRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    updated = resolve_alert(db, alert, username=user.username, note=payload.note)
    record_audit_log(
        db,
        action="alerts.resolve",
        username=user.username,
        user_id=user.id,
        resource_type="alert",
        resource_id=str(alert.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
    )
    return AlertOut.model_validate(updated)
