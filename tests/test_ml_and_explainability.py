from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.models.entities import ModelVersion
from backend.services.model_service import execute_training_job, promote_model_version
from backend.services.risk_service import run_hazard_prediction
from ml.anomaly.detector import detect_environmental_anomalies
from ml.evaluation.metrics import assert_no_leakage
from tests.conftest import get_auth_header


def test_leakage_assertion_catches_overlap():
    assert assert_no_leakage([0, 1, 2], [3, 4], [5, 6]) is True
    with pytest.raises(ValueError):
        assert_no_leakage([0, 1, 2], [2, 3], [4, 5])


def test_tabular_training_prediction_shap_and_alerts(client, db_session, tmp_path: Path):
    analyst_hdr = get_auth_header(client, "analyst", "Analyst@Geo2026!")
    admin_hdr = get_auth_header(client, "admin", "Admin@Geo2026!")

    # Train flood Random Forest via API
    train_resp = client.post(
        "/api/v1/models/train",
        json={"hazard_type": "flood", "algorithm": "random_forest"},
        headers=analyst_hdr,
    )
    assert train_resp.status_code == 200, train_resp.text
    model_id = train_resp.json()["model"]["id"]
    assert train_resp.json()["model"]["status"] == "validated"

    # Analyst cannot promote (admin only)
    assert client.post(f"/api/v1/models/{model_id}/promote", headers=analyst_hdr).status_code == 403
    # Admin promotes validated model
    prom = client.post(f"/api/v1/models/{model_id}/promote", headers=admin_hdr)
    assert prom.status_code == 200
    assert prom.json()["status"] == "production"

    # Candidate/unvalidated model promotion must be blocked
    unvalidated = ModelVersion(
        name="unvalidated_dummy",
        hazard_type="flood",
        algorithm="random_forest",
        version="v0.0",
        status="candidate",
        artifact_path=str(tmp_path / "missing.joblib"),
    )
    db_session.add(unvalidated)
    db_session.commit()
    with pytest.raises(ValueError):
        promote_model_version(db_session, unvalidated)

    # Run prediction with SHAP & auto-alert on extreme rainfall features
    pred_resp = client.post(
        "/api/v1/predictions/run",
        json={
            "hazard_type": "flood",
            "latitude": 26.1445,
            "longitude": 91.7362,
            "features": {
                "rainfall_mm": 180.0,
                "rainfall_7d_mm": 420.0,
                "elevation_m": 15.0,
                "slope_deg": 1.2,
                "river_distance_m": 150.0,
                "soil_moisture": 0.92,
            },
            "data_origin": "synthetic_simulation",
            "create_alert_if_high": True,
        },
        headers=analyst_hdr,
    )
    assert pred_resp.status_code == 201, pred_resp.text
    pred_body = pred_resp.json()
    assert 0.0 <= pred_body["probability"] <= 1.0
    assert len(pred_body["shap_explanation_json"]["contributions"]) > 0
    assert "statistical" in pred_body["explanation_text"].lower()

    # Check alert workflow
    alerts_resp = client.get("/api/v1/alerts")
    assert alerts_resp.status_code == 200
    if alerts_resp.json()["total"] > 0:
        aid = alerts_resp.json()["items"][0]["id"]
        ack = client.post(f"/api/v1/alerts/{aid}/acknowledge", headers=analyst_hdr)
        assert ack.status_code == 200
        assert ack.json()["status"] == "acknowledged"
        res = client.post(f"/api/v1/alerts/{aid}/resolve", json={"note": "Verified"}, headers=analyst_hdr)
        assert res.status_code == 200
        assert res.json()["status"] == "resolved"


def test_isolation_forest_and_statistical_anomaly_detection():
    rng = np.random.default_rng(7)
    rows = [
        {
            "id": i,
            "region_id": 1,
            "observed_at": f"2026-10-{i+1:02d}T00:00:00Z",
            "rainfall_mm": float(rng.normal(20, 4)),
            "temperature_c": float(rng.normal(25, 2)),
            "humidity_pct": float(rng.normal(65, 5)),
            "data_origin": "historical_analysis",
        }
        for i in range(25)
    ]
    rows.append(
        {
            "id": 999,
            "region_id": 1,
            "observed_at": "2026-10-28T00:00:00Z",
            "rainfall_mm": 240.0,
            "temperature_c": 48.0,
            "humidity_pct": 12.0,
            "data_origin": "historical_analysis",
        }
    )
    findings = detect_environmental_anomalies(pd.DataFrame(rows), contamination=0.08, z_threshold=2.5)
    assert len(findings) >= 1
    assert any(f["observation_id"] == 999 for f in findings)
