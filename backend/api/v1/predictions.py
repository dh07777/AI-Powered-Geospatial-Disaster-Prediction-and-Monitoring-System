from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, get_current_user_optional, require_roles
from backend.core.logging import request_id_ctx
from backend.db.session import get_db
from backend.models.entities import Prediction, User
from backend.schemas.common import PaginatedResponse, PredictionOut, PredictionRequest
from backend.services.audit_service import record_audit_log
from backend.services.risk_service import run_hazard_prediction

router = APIRouter(prefix="/predictions", tags=["Predictions"])


class ScenarioComparisonRequest(BaseModel):
    hazard_type: str = Field(..., pattern="^(flood|landslide|wildfire|drought|extreme_rainfall|cyclone)$")
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    region_id: int | None = None
    scenarios: list[dict] = Field(..., min_length=1, max_length=6)


@router.get("", response_model=PaginatedResponse[PredictionOut])
def list_predictions(
    hazard_type: str | None = None,
    risk_category: str | None = None,
    data_origin: str | None = None,
    region_id: int | None = None,
    sort_by: str = Query(default="created_at", pattern="^(created_at|probability|risk_score|id)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Prediction)
    if hazard_type:
        q = q.filter(Prediction.hazard_type == hazard_type)
    if risk_category:
        q = q.filter(Prediction.risk_category == risk_category)
    if data_origin:
        q = q.filter(Prediction.data_origin == data_origin)
    if region_id:
        q = q.filter(Prediction.region_id == region_id)

    col = getattr(Prediction, sort_by)
    q = q.order_by(desc(col) if sort_order == "desc" else asc(col))

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[PredictionOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.post("/run", response_model=PredictionOut, status_code=201)
def create_prediction(
    payload: PredictionRequest,
    request: Request,
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    try:
        pred = run_hazard_prediction(
            db=db,
            hazard_type=payload.hazard_type,
            latitude=payload.latitude,
            longitude=payload.longitude,
            features=payload.features,
            data_origin=payload.data_origin,
            region_id=payload.region_id,
            scenario_name=payload.scenario_name,
            model_version_id=payload.model_version_id,
            create_alert_if_high=payload.create_alert_if_high,
            created_by=user.username if user else "interactive_session",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record_audit_log(
        db,
        action="predictions.run",
        username=user.username if user else "anonymous",
        user_id=user.id if user else None,
        resource_type="prediction",
        resource_id=str(pred.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
        status_code=201,
        details={"hazard_type": payload.hazard_type, "probability": pred.probability},
    )
    return PredictionOut.model_validate(pred)


@router.post("/scenarios")
def run_scenario_comparison(
    payload: ScenarioComparisonRequest,
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    results = []
    for idx, sc in enumerate(payload.scenarios):
        name = str(sc.get("name") or f"Scenario {idx + 1}")
        feats = sc.get("features") or {}
        try:
            pred = run_hazard_prediction(
                db=db,
                hazard_type=payload.hazard_type,
                latitude=payload.latitude,
                longitude=payload.longitude,
                features=feats,
                data_origin="synthetic_simulation",
                region_id=payload.region_id,
                scenario_name=name,
                create_alert_if_high=False,
                created_by=user.username if user else "scenario_explorer",
            )
            results.append(PredictionOut.model_validate(pred))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"hazard_type": payload.hazard_type, "scenarios": results}


@router.get("/{prediction_id}", response_model=PredictionOut)
def get_prediction(prediction_id: int, db: Session = Depends(get_db)):
    pred = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not pred:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    return PredictionOut.model_validate(pred)
