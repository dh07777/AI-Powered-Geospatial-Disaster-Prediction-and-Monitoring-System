from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

from backend.services.geospatial_service import (
    cluster_disaster_events_dbscan,
    inspect_geotiff_raster,
    proximity_analysis,
    spatial_join_events_to_regions,
)
from backend.services.ingestion_service import ingest_csv_file, validate_environmental_dataframe
from tests.conftest import get_auth_header


def test_validation_preserves_missing_and_nullifies_outliers():
    df = pd.DataFrame(
        [
            {"latitude": 26.1, "longitude": 91.7, "humidity_pct": 140.0, "rainfall_mm": None},
            {"latitude": 99.0, "longitude": 10.0, "humidity_pct": 50.0, "rainfall_mm": 12.0},
        ]
    )
    valid_df, summary = validate_environmental_dataframe(df)
    assert summary["valid_rows"] == 1
    assert summary["rejected_rows"] == 1
    assert summary["outliers_nullified"]["humidity_pct"] == 1
    assert pd.isna(valid_df.iloc[0]["humidity_pct"])
    assert pd.isna(valid_df.iloc[0]["rainfall_mm"])


def test_csv_ingestion_and_geospatial_operations(db_session, tmp_path: Path):
    csv_file = tmp_path / "env_test.csv"
    pd.DataFrame(
        [
            {
                "observed_at": datetime.now(timezone.utc).isoformat(),
                "latitude": 26.1445,
                "longitude": 91.7362,
                "rainfall_mm": 45.0,
                "temperature_c": 29.0,
                "humidity_pct": 80.0,
            }
        ]
    ).to_csv(csv_file, index=False)

    ds, job = ingest_csv_file(db_session, csv_file, dataset_name="unit_test_env", triggered_by="pytest")
    assert job.status == "completed"
    assert job.records_ingested == 1
    assert len(ds.checksum_sha256) == 64

    # GeoTIFF inspection
    tif_path = tmp_path / "test_dem.tif"
    arr = np.ones((16, 16), dtype=np.float32) * 250.0
    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=16,
        width=16,
        count=1,
        dtype=arr.dtype,
        crs="EPSG:4326",
        transform=from_origin(91.5, 26.3, 0.01, 0.01),
    ) as dst:
        dst.write(arr, 1)
    raster_meta = inspect_geotiff_raster(tif_path)
    assert raster_meta["band1_stats"]["mean"] == 250.0

    # Spatial join & proximity
    sj = spatial_join_events_to_regions(db_session)
    assert len(sj) >= 15
    prox = proximity_analysis(db_session, 26.1445, 91.7362, radius_km=100.0)
    assert prox["nearest_region"]["code"] == "IN-AS-KAM"


def test_disaster_crud_and_dbscan_clustering(client, db_session):
    analyst_hdr = get_auth_header(client, "analyst", "Analyst@Geo2026!")
    for idx in range(3):
        resp = client.post(
            "/api/v1/disasters",
            json={
                "hazard_type": "flood",
                "title": f"Cluster Flood Event {idx}",
                "latitude": 26.14 + idx * 0.01,
                "longitude": 91.73 + idx * 0.01,
                "occurred_at": "2026-10-01T00:00:00Z",
                "severity": "high",
                "data_origin": "historical_analysis",
                "source_name": "pytest",
            },
            headers=analyst_hdr,
        )
        assert resp.status_code == 201

    clusters = cluster_disaster_events_dbscan(db_session, hazard_type="flood", eps_km=50.0, min_samples=2)
    assert len(clusters["clusters"]) >= 1


def test_dataset_upload_endpoint_and_extension_guard(client, tmp_path: Path):
    analyst_hdr = get_auth_header(client, "analyst", "Analyst@Geo2026!")

    # Reject disallowed extension
    bad_resp = client.post(
        "/api/v1/datasets/upload",
        data={"dataset_name": "BadScript", "data_origin": "historical_analysis"},
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        headers=analyst_hdr,
    )
    assert bad_resp.status_code == 400

    # Accept valid CSV upload
    csv_bytes = b"observed_at,latitude,longitude,rainfall_mm,temperature_c\n2026-11-01T00:00:00Z,26.14,91.73,55.2,27.1\n"
    ok_resp = client.post(
        "/api/v1/datasets/upload",
        data={"dataset_name": "API Uploaded CSV", "data_origin": "historical_analysis"},
        files={"file": ("upload_env.csv", csv_bytes, "text/csv")},
        headers=analyst_hdr,
    )
    assert ok_resp.status_code == 200, ok_resp.text
    assert ok_resp.json()["ingestion_job"]["records_ingested"] == 1

