from __future__ import annotations

import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user_optional
from backend.db.session import get_db
from backend.models.entities import EnvironmentalObservation, User
from backend.schemas.common import EnvironmentalObservationOut, PaginatedResponse
from backend.services.ingestion_service import (
    fetch_open_meteo_live_observation,
    fetch_usgs_earthquakes_live,
)

router = APIRouter(prefix="/environment", tags=["Environmental Data"])


@router.get("/observations", response_model=PaginatedResponse[EnvironmentalObservationOut])
def list_observations(
    region_id: int | None = None,
    data_origin: str | None = None,
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(EnvironmentalObservation)
    if region_id:
        q = q.filter(EnvironmentalObservation.region_id == region_id)
    if data_origin:
        q = q.filter(EnvironmentalObservation.data_origin == data_origin)

    q = q.order_by(
        desc(EnvironmentalObservation.observed_at)
        if sort_order == "desc"
        else asc(EnvironmentalObservation.observed_at)
    )
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[EnvironmentalObservationOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/summary")
def environmental_summary(region_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(
        func.count(EnvironmentalObservation.id),
        func.avg(EnvironmentalObservation.rainfall_mm),
        func.max(EnvironmentalObservation.rainfall_mm),
        func.avg(EnvironmentalObservation.temperature_c),
        func.avg(EnvironmentalObservation.humidity_pct),
        func.avg(EnvironmentalObservation.soil_moisture),
        func.avg(EnvironmentalObservation.ndvi),
    )
    if region_id:
        q = q.filter(EnvironmentalObservation.region_id == region_id)
    row = q.first()
    return {
        "observation_count": int(row[0] or 0),
        "avg_rainfall_mm": round(float(row[1]), 2) if row[1] is not None else None,
        "max_rainfall_mm": round(float(row[2]), 2) if row[2] is not None else None,
        "avg_temperature_c": round(float(row[3]), 2) if row[3] is not None else None,
        "avg_humidity_pct": round(float(row[4]), 2) if row[4] is not None else None,
        "avg_soil_moisture": round(float(row[5]), 3) if row[5] is not None else None,
        "avg_ndvi": round(float(row[6]), 3) if row[6] is not None else None,
    }


@router.post("/live/open-meteo")
def sync_live_weather(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    return fetch_open_meteo_live_observation(
        db, latitude=latitude, longitude=longitude, triggered_by=user.username if user else "interactive"
    )


@router.post("/live/usgs-earthquakes")
def sync_live_usgs(
    min_magnitude: float = Query(default=4.5, ge=2.5, le=9.0),
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    return fetch_usgs_earthquakes_live(
        db, min_magnitude=min_magnitude, triggered_by=user.username if user else "interactive"
    )
