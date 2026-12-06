from __future__ import annotations

import math

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user_optional
from backend.db.session import get_db
from backend.models.entities import Anomaly, EnvironmentalObservation, Region, User
from backend.schemas.common import AnomalyOut, PaginatedResponse
from backend.services.alert_service import create_anomaly_alert
from ml.anomaly.detector import detect_environmental_anomalies

router = APIRouter(prefix="/anomalies", tags=["Anomaly Detection"])


@router.get("", response_model=PaginatedResponse[AnomalyOut])
def list_anomalies(
    severity: str | None = None,
    metric_name: str | None = None,
    region_id: int | None = None,
    is_resolved: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Anomaly)
    if severity:
        q = q.filter(Anomaly.severity == severity)
    if metric_name:
        q = q.filter(Anomaly.metric_name == metric_name)
    if region_id:
        q = q.filter(Anomaly.region_id == region_id)
    if is_resolved is not None:
        q = q.filter(Anomaly.is_resolved == is_resolved)

    q = q.order_by(desc(Anomaly.detected_at))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[AnomalyOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.post("/scan")
def run_anomaly_scan(
    region_id: int | None = None,
    contamination: float = Query(default=0.08, ge=0.01, le=0.3),
    z_threshold: float = Query(default=2.5, ge=1.5, le=5.0),
    _user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    q = db.query(EnvironmentalObservation)
    if region_id:
        q = q.filter(EnvironmentalObservation.region_id == region_id)
    observations = q.order_by(EnvironmentalObservation.observed_at.desc()).limit(600).all()

    if len(observations) < 8:
        return {"scanned_observations": len(observations), "anomalies_detected": 0, "items": []}

    rows = [
        {
            "id": o.id,
            "region_id": o.region_id,
            "observed_at": o.observed_at,
            "rainfall_mm": o.rainfall_mm,
            "rainfall_7d_mm": o.rainfall_7d_mm,
            "temperature_c": o.temperature_c,
            "humidity_pct": o.humidity_pct,
            "wind_speed_kmh": o.wind_speed_kmh,
            "pressure_hpa": o.pressure_hpa,
            "soil_moisture": o.soil_moisture,
            "data_origin": o.data_origin,
        }
        for o in observations
    ]
    df = pd.DataFrame(rows)
    findings = detect_environmental_anomalies(df, contamination=contamination, z_threshold=z_threshold)

    created = []
    for f in findings:
        exists = (
            db.query(Anomaly)
            .filter(
                Anomaly.observation_id == f["observation_id"],
                Anomaly.metric_name == f["metric_name"],
                Anomaly.detector_type == f["detector_type"],
            )
            .first()
        )
        if exists:
            continue
        anom = Anomaly(**f)
        db.add(anom)
        db.flush()
        region = db.query(Region).filter(Region.id == anom.region_id).first() if anom.region_id else None
        create_anomaly_alert(db, anom, region=region)
        created.append(AnomalyOut.model_validate(anom))

    db.commit()
    return {
        "scanned_observations": len(observations),
        "anomalies_detected": len(created),
        "items": created,
    }


@router.post("/{anomaly_id}/resolve", response_model=AnomalyOut)
def resolve_anomaly(anomaly_id: int, db: Session = Depends(get_db)):
    anom = db.query(Anomaly).filter(Anomaly.id == anomaly_id).first()
    if not anom:
        raise HTTPException(status_code=404, detail="Anomaly not found.")
    anom.is_resolved = True
    db.commit()
    db.refresh(anom)
    return AnomalyOut.model_validate(anom)
