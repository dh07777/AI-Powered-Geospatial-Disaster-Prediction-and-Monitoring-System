from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, require_roles
from backend.core.logging import request_id_ctx
from backend.db.session import get_db
from backend.models.entities import DisasterEvent, User
from backend.schemas.common import DisasterEventCreate, DisasterEventOut, PaginatedResponse
from backend.services.audit_service import record_audit_log
from backend.services.geospatial_service import find_nearest_or_containing_region

router = APIRouter(prefix="/disasters", tags=["Disasters"])


@router.get("", response_model=PaginatedResponse[DisasterEventOut])
def list_disasters(
    hazard_type: str | None = None,
    severity: str | None = None,
    data_origin: str | None = None,
    region_id: int | None = None,
    search: str | None = None,
    sort_by: str = Query(default="occurred_at", pattern="^(occurred_at|severity|hazard_type|id)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(DisasterEvent)
    if hazard_type:
        q = q.filter(DisasterEvent.hazard_type == hazard_type)
    if severity:
        q = q.filter(DisasterEvent.severity == severity)
    if data_origin:
        q = q.filter(DisasterEvent.data_origin == data_origin)
    if region_id:
        q = q.filter(DisasterEvent.region_id == region_id)
    if search:
        q = q.filter(DisasterEvent.title.ilike(f"%{search}%"))

    col = getattr(DisasterEvent, sort_by)
    q = q.order_by(desc(col) if sort_order == "desc" else asc(col))

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    total_pages = max(1, math.ceil(total / page_size))

    return PaginatedResponse(
        items=[DisasterEventOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=DisasterEventOut, status_code=201)
def create_disaster_event(
    payload: DisasterEventCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
):
    region_id = payload.region_id
    if region_id is None:
        region, _ = find_nearest_or_containing_region(db, payload.latitude, payload.longitude)
        region_id = region.id if region else None

    ev = DisasterEvent(
        hazard_type=payload.hazard_type,
        title=payload.title,
        region_id=region_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        occurred_at=payload.occurred_at,
        severity=payload.severity,
        magnitude_or_intensity=payload.magnitude_or_intensity,
        affected_population=payload.affected_population,
        economic_loss_usd=payload.economic_loss_usd,
        data_origin=payload.data_origin,
        source_name=payload.source_name,
        description=payload.description,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)

    record_audit_log(
        db,
        action="disasters.create",
        username=user.username,
        user_id=user.id,
        resource_type="disaster_event",
        resource_id=str(ev.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
        status_code=201,
    )
    return DisasterEventOut.model_validate(ev)


@router.get("/{event_id}", response_model=DisasterEventOut)
def get_disaster_event(event_id: int, db: Session = Depends(get_db)):
    ev = db.query(DisasterEvent).filter(DisasterEvent.id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Disaster event not found.")
    return DisasterEventOut.model_validate(ev)
