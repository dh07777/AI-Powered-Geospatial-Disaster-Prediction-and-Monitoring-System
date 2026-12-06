from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, require_roles
from backend.core.logging import request_id_ctx
from backend.db.session import get_db
from backend.models.entities import (
    Alert,
    Anomaly,
    Dataset,
    DisasterEvent,
    EnvironmentalObservation,
    ModelVersion,
    Prediction,
    Region,
    SystemSetting,
    User,
)
from backend.schemas.common import SettingUpdateRequest
from backend.services.audit_service import record_audit_log
from backend.services.risk_service import compare_regions_risk

router = APIRouter(prefix="/analytics", tags=["Analytics & Settings"])


@router.get("/overview")
def executive_overview(db: Session = Depends(get_db)):
    total_regions = db.query(Region).count()
    total_events = db.query(DisasterEvent).count()
    total_predictions = db.query(Prediction).count()
    active_alerts = db.query(Alert).filter(Alert.status == "active").count()
    unresolved_anomalies = db.query(Anomaly).filter(Anomaly.is_resolved.is_(False)).count()
    total_observations = db.query(EnvironmentalObservation).count()
    total_datasets = db.query(Dataset).count()
    prod_models = db.query(ModelVersion).filter(ModelVersion.status == "production").count()

    hazard_counts = [
        {"hazard_type": row[0], "count": int(row[1])}
        for row in db.query(DisasterEvent.hazard_type, func.count(DisasterEvent.id))
        .group_by(DisasterEvent.hazard_type)
        .all()
    ]
    risk_tier_counts = [
        {"risk_category": row[0], "count": int(row[1])}
        for row in db.query(Prediction.risk_category, func.count(Prediction.id))
        .group_by(Prediction.risk_category)
        .all()
    ]
    origin_counts = [
        {"data_origin": row[0], "count": int(row[1])}
        for row in db.query(Prediction.data_origin, func.count(Prediction.id))
        .group_by(Prediction.data_origin)
        .all()
    ]

    return {
        "kpis": {
            "monitored_regions": total_regions,
            "historical_and_live_events": total_events,
            "predictions_executed": total_predictions,
            "active_analytical_alerts": active_alerts,
            "unresolved_anomalies": unresolved_anomalies,
            "environmental_observations": total_observations,
            "registered_datasets": total_datasets,
            "production_models": prod_models,
        },
        "events_by_hazard": hazard_counts,
        "predictions_by_risk_tier": risk_tier_counts,
        "predictions_by_origin": origin_counts,
        "region_risk_comparison": compare_regions_risk(db)[:10],
        "disclaimer": (
            "Metrics reflect ingested historical/benchmark datasets, analytical predictions, and public feeds; "
            "all risk notifications are analytical and do not replace official emergency authorities."
        ),
    }


@router.get("/region-comparison")
def region_comparison(hazard_type: str | None = None, db: Session = Depends(get_db)):
    return {"regions": compare_regions_risk(db, hazard_type=hazard_type)}


@router.get("/settings")
def get_settings_all(db: Session = Depends(get_db)):
    rows = db.query(SystemSetting).order_by(SystemSetting.category.asc()).all()
    return [
        {
            "key": s.key,
            "category": s.category,
            "description": s.description,
            "value_json": s.value_json,
            "updated_by": s.updated_by,
            "updated_at": s.updated_at,
        }
        for s in rows
    ]


@router.put("/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not setting:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found.")
    setting.value_json = payload.value_json
    if payload.description is not None:
        setting.description = payload.description
    setting.updated_by = user.username
    setting.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(setting)

    record_audit_log(
        db,
        action="settings.update",
        username=user.username,
        user_id=user.id,
        resource_type="system_setting",
        resource_id=key,
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
    )
    return {
        "key": setting.key,
        "value_json": setting.value_json,
        "updated_by": setting.updated_by,
        "updated_at": setting.updated_at,
    }
