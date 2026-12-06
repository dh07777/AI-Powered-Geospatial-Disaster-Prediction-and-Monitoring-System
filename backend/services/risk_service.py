from __future__ import annotations

from typing import Any

import joblib
import numpy as np
from sqlalchemy.orm import Session

from backend.models.entities import ModelVersion, Prediction, Region, SystemSetting
from backend.services.alert_service import maybe_create_prediction_alert
from backend.services.geospatial_service import find_nearest_or_containing_region
from ml.explainability.shap_explainer import (
    build_human_readable_explanation,
    compute_local_shap_explanation,
)
from ml.pipelines.tabular_models import predict_tabular_bundle


def get_risk_thresholds(db: Session) -> dict[str, float]:
    setting = db.query(SystemSetting).filter(SystemSetting.key == "risk_thresholds").first()
    if setting and isinstance(setting.value_json, dict):
        return {
            "low_max": float(setting.value_json.get("low_max", 0.25)),
            "moderate_max": float(setting.value_json.get("moderate_max", 0.50)),
            "high_max": float(setting.value_json.get("high_max", 0.75)),
        }
    return {"low_max": 0.25, "moderate_max": 0.50, "high_max": 0.75}


def classify_risk_category(probability: float, thresholds: dict[str, float]) -> str:
    if probability < thresholds["low_max"]:
        return "low"
    if probability < thresholds["moderate_max"]:
        return "moderate"
    if probability < thresholds["high_max"]:
        return "high"
    return "critical"


def _select_model(
    db: Session,
    hazard_type: str,
    model_version_id: int | None = None,
) -> ModelVersion:
    if model_version_id is not None:
        mv = db.query(ModelVersion).filter(ModelVersion.id == model_version_id).first()
        if not mv:
            raise ValueError(f"ModelVersion id={model_version_id} not found.")
        if mv.hazard_type != hazard_type:
            raise ValueError(f"ModelVersion {mv.id} belongs to hazard '{mv.hazard_type}', not '{hazard_type}'.")
        return mv

    # Prefer production model, then validated model
    mv = (
        db.query(ModelVersion)
        .filter(ModelVersion.hazard_type == hazard_type, ModelVersion.status == "production")
        .order_by(ModelVersion.promoted_at.desc(), ModelVersion.trained_at.desc())
        .first()
    )
    if not mv:
        mv = (
            db.query(ModelVersion)
            .filter(ModelVersion.hazard_type == hazard_type, ModelVersion.status == "validated")
            .order_by(ModelVersion.trained_at.desc())
            .first()
        )
    if not mv:
        raise ValueError(
            f"No validated or production model registered for hazard '{hazard_type}'. "
            "Train and validate a model first."
        )
    return mv


def run_hazard_prediction(
    db: Session,
    hazard_type: str,
    latitude: float,
    longitude: float,
    features: dict[str, float],
    data_origin: str = "synthetic_simulation",
    region_id: int | None = None,
    scenario_name: str | None = None,
    model_version_id: int | None = None,
    create_alert_if_high: bool = True,
    created_by: str = "system",
) -> Prediction:
    mv = _select_model(db, hazard_type, model_version_id=model_version_id)

    region: Region | None = None
    if region_id is not None:
        region = db.query(Region).filter(Region.id == region_id).first()
    if region is None:
        region, _ = find_nearest_or_containing_region(db, latitude, longitude)

    # Enrich elevation/slope only from region profile when user leaves them unset
    enriched_features = dict(features)
    if region is not None:
        if "elevation_m" not in enriched_features and region.elevation_mean_m:
            enriched_features["elevation_m"] = region.elevation_mean_m
        if "slope_deg" not in enriched_features and region.slope_mean_deg:
            enriched_features["slope_deg"] = region.slope_mean_deg

    if mv.algorithm in ("random_forest", "xgboost", "lightgbm"):
        prob, confidence, x_imp, bundle = predict_tabular_bundle(mv.artifact_path, enriched_features)
        shap_payload = compute_local_shap_explanation(
            model=bundle["model"],
            algorithm=mv.algorithm,
            X_row=x_imp,
            feature_names=bundle["feature_names"],
            background_X=bundle.get("background_X"),
        )
        resolved_features = bundle["resolved_features"]
        coverage_note = (
            f"{bundle['provided_count']}/{bundle['total_features']} features supplied; "
            f"{len(bundle['medians_used'])} training-median defaults applied; "
            f"{bundle['out_of_range_count']} out-of-training-range inputs."
        )
    else:
        from ml.pipelines.temporal_nn import predict_temporal_rnn

        prob, confidence, rnn_meta = predict_temporal_rnn(mv.artifact_path, enriched_features)
        resolved_features = rnn_meta["resolved_features"]
        # Deterministic sensitivity attribution for temporal RNN
        contributions = []
        for fname, fval in resolved_features.items():
            delta_dict = dict(resolved_features)
            delta_dict[fname] = fval * 1.1 + 0.5
            p_plus, _, _ = predict_temporal_rnn(mv.artifact_path, delta_dict)
            diff = p_plus - prob
            contributions.append(
                {
                    "feature": fname,
                    "value": round(float(fval), 4),
                    "shap_value": round(float(diff), 5),
                    "importance_abs": round(abs(float(diff)), 5),
                    "direction": "increases_risk" if diff >= 0 else "decreases_risk",
                }
            )
        contributions.sort(key=lambda c: c["importance_abs"], reverse=True)
        shap_payload = {
            "method": "temporal_rnn_perturbation_attribution",
            "base_value": round(prob, 4),
            "contributions": contributions,
            "disclaimer": "Attributions measure local model sensitivity, not causal proof.",
        }
        coverage_note = f"Sequence length {rnn_meta['seq_len']} evaluation using PyTorch {mv.algorithm.upper()}."

    thresholds = get_risk_thresholds(db)
    risk_category = classify_risk_category(prob, thresholds)
    risk_score = round(prob * 100.0, 2)

    freshness = (
        "live_feed_current"
        if data_origin == "live_observation"
        else "historical_replay"
        if data_origin == "historical_analysis"
        else "simulated_scenario"
    )

    explanation_text = build_human_readable_explanation(
        hazard_type=hazard_type,
        probability=prob,
        risk_category=risk_category,
        confidence=confidence,
        shap_payload=shap_payload,
        data_origin=data_origin,
        limitations=mv.limitations,
    )

    pred = Prediction(
        region_id=region.id if region else None,
        hazard_type=hazard_type,
        model_version_id=mv.id,
        latitude=round(float(latitude), 5),
        longitude=round(float(longitude), 5),
        probability=round(float(prob), 4),
        risk_score=risk_score,
        risk_category=risk_category,
        confidence=confidence,
        data_origin=data_origin,
        data_freshness=freshness,
        coverage_note=coverage_note,
        limitations=mv.limitations,
        input_features_json=resolved_features,
        shap_explanation_json=shap_payload,
        explanation_text=explanation_text,
        scenario_name=scenario_name,
        created_by=created_by,
    )
    db.add(pred)
    db.commit()
    db.refresh(pred)

    if create_alert_if_high:
        maybe_create_prediction_alert(db, pred, region=region)

    return pred


def compare_regions_risk(db: Session, hazard_type: str | None = None) -> list[dict[str, Any]]:
    regions = db.query(Region).all()
    results: list[dict[str, Any]] = []
    for region in regions:
        q = db.query(Prediction).filter(Prediction.region_id == region.id)
        if hazard_type:
            q = q.filter(Prediction.hazard_type == hazard_type)
        preds = q.order_by(Prediction.created_at.desc()).limit(25).all()
        avg_score = round(float(np.mean([p.risk_score for p in preds])), 2) if preds else 0.0
        max_score = round(float(np.max([p.risk_score for p in preds])), 2) if preds else 0.0
        latest = preds[0] if preds else None
        results.append(
            {
                "region_id": region.id,
                "code": region.code,
                "name": region.name,
                "country": region.country,
                "population": region.population,
                "elevation_mean_m": region.elevation_mean_m,
                "prediction_count": len(preds),
                "avg_risk_score": avg_score,
                "max_risk_score": max_score,
                "latest_risk_category": latest.risk_category if latest else "unassessed",
                "latest_hazard": latest.hazard_type if latest else None,
            }
        )
    results.sort(key=lambda r: r["max_risk_score"], reverse=True)
    return results
