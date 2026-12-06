from tests.conftest import get_auth_header


def test_health_endpoint_and_request_id(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert "X-Request-ID" in resp.headers
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["operational_early_warning_claim"] is False


def test_auth_login_and_rbac_enforcement(client):
    # Bad credentials rejected
    bad = client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    viewer_hdr = get_auth_header(client, "viewer", "Viewer@Geo2026!")
    analyst_hdr = get_auth_header(client, "analyst", "Analyst@Geo2026!")
    admin_hdr = get_auth_header(client, "admin", "Admin@Geo2026!")

    # Viewer cannot access admin audit logs or train models
    assert client.get("/api/v1/auth/audit-logs", headers=viewer_hdr).status_code == 403
    assert (
        client.post(
            "/api/v1/models/train",
            json={"hazard_type": "flood", "algorithm": "random_forest"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )

    # Analyst cannot update system settings (admin only)
    assert (
        client.put(
            "/api/v1/analytics/settings/risk_thresholds",
            json={"value_json": {"low_max": 0.25, "moderate_max": 0.5, "high_max": 0.75}},
            headers=analyst_hdr,
        ).status_code
        == 403
    )

    # Admin can access audit logs & update settings
    assert client.get("/api/v1/auth/audit-logs", headers=admin_hdr).status_code == 200
    upd = client.put(
        "/api/v1/analytics/settings/risk_thresholds",
        json={"value_json": {"low_max": 0.25, "moderate_max": 0.5, "high_max": 0.75, "critical_min": 0.75}},
        headers=admin_hdr,
    )
    assert upd.status_code == 200


def test_core_analytics_geospatial_and_scenario_endpoints(client):
    analyst_hdr = get_auth_header(client, "analyst", "Analyst@Geo2026!")

    assert client.get("/api/v1/analytics/overview").status_code == 200
    assert client.get("/api/v1/analytics/region-comparison").status_code == 200
    assert client.get("/api/v1/analytics/settings").status_code == 200
    assert client.get("/api/v1/geospatial/regions").status_code == 200
    assert client.get("/api/v1/geospatial/heatmap").status_code == 200
    assert client.get("/api/v1/geospatial/rasters").status_code == 200
    assert client.get("/api/v1/geospatial/folium-map").status_code == 200
    assert client.get("/api/v1/environment/observations").status_code == 200
    assert client.get("/api/v1/environment/summary").status_code == 200
    assert client.get("/api/v1/datasets").status_code == 200
    assert client.get("/api/v1/datasets/jobs").status_code == 200
    assert client.get("/api/v1/models").status_code == 200
    assert client.get("/api/v1/models/training-runs").status_code == 200
    assert client.get("/api/v1/models/compare").status_code == 200
    assert client.get("/api/v1/alerts/meta").status_code == 200

    # Train + run multi-scenario comparison
    tr = client.post(
        "/api/v1/models/train",
        json={"hazard_type": "wildfire", "algorithm": "lightgbm"},
        headers=analyst_hdr,
    )
    assert tr.status_code == 200
    sc = client.post(
        "/api/v1/predictions/scenarios",
        json={
            "hazard_type": "wildfire",
            "latitude": 39.6254,
            "longitude": -121.537,
            "scenarios": [
                {"name": "Mild", "features": {"temperature_c": 18, "humidity_pct": 75, "wind_speed_kmh": 8}},
                {"name": "Extreme", "features": {"temperature_c": 41, "humidity_pct": 12, "wind_speed_kmh": 58}},
            ],
        },
        headers=analyst_hdr,
    )
    assert sc.status_code == 200
    assert len(sc.json()["scenarios"]) == 2

