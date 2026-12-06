from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import httpx
import pandas as pd
import rasterio
from sqlalchemy.orm import Session

from backend.models.entities import (
    Dataset,
    DisasterEvent,
    EnvironmentalObservation,
    IngestionJob,
    Region,
)
from backend.services.geospatial_service import find_nearest_or_containing_region


ALLOWED_UPLOAD_EXTENSIONS = {".csv", ".geojson", ".json", ".tif", ".tiff", ".png"}


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_environmental_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Validate environmental observation schema, coordinates, physical bounds, and missingness.
    Never silently replaces missing live/observed fields with fabricated values.
    """
    required_cols = {"latitude", "longitude"}
    missing_req = required_cols - set(df.columns)
    if missing_req:
        raise ValueError(f"Missing required coordinate columns: {sorted(missing_req)}")

    total_rows = len(df)
    valid_mask = (
        pd.to_numeric(df["latitude"], errors="coerce").between(-90.0, 90.0)
        & pd.to_numeric(df["longitude"], errors="coerce").between(-180.0, 180.0)
    )
    valid_df = df[valid_mask].copy()
    rejected = int(total_rows - len(valid_df))

    # Physical range checks (nullify impossible sensor spikes instead of fabricating)
    bounds = {
        "humidity_pct": (0.0, 100.0),
        "soil_moisture": (0.0, 1.0),
        "ndvi": (-1.0, 1.0),
        "rainfall_mm": (0.0, 2000.0),
        "temperature_c": (-65.0, 65.0),
        "pressure_hpa": (850.0, 1085.0),
        "wind_speed_kmh": (0.0, 420.0),
    }
    outliers_nullified: dict[str, int] = {}
    for col, (lo, hi) in bounds.items():
        if col in valid_df.columns:
            num = pd.to_numeric(valid_df[col], errors="coerce")
            bad = num.notna() & (~num.between(lo, hi))
            outliers_nullified[col] = int(bad.sum())
            num[bad] = None
            valid_df[col] = num

    missing_rates = {
        col: round(float(valid_df[col].isna().mean()), 4)
        for col in valid_df.columns
    }
    summary = {
        "total_rows": total_rows,
        "valid_rows": int(len(valid_df)),
        "rejected_rows": rejected,
        "outliers_nullified": outliers_nullified,
        "missing_rates": missing_rates,
        "columns": list(valid_df.columns),
    }
    return valid_df, summary


def ingest_csv_file(
    db: Session,
    file_path: Path,
    dataset_name: str,
    version: str = "v1.0",
    data_origin: str = "historical_analysis",
    license_name: str = "Open Benchmark",
    triggered_by: str = "system",
) -> tuple[Dataset, IngestionJob]:
    job = IngestionJob(
        source_name=f"csv:{file_path.name}",
        source_url=str(file_path),
        status="running",
        triggered_by=triggered_by,
    )
    db.add(job)
    db.flush()

    try:
        df = pd.read_csv(file_path)
        valid_df, summary = validate_environmental_dataframe(df)
        checksum = compute_sha256(file_path)

        dataset = Dataset(
            name=dataset_name,
            version=version,
            source_type="csv_upload",
            data_origin=data_origin,
            license=license_name,
            format="csv",
            file_path=str(file_path),
            row_count=len(valid_df),
            schema_json={"columns": list(valid_df.columns)},
            checksum_sha256=checksum,
            coverage_notes=f"Validated CSV ingestion ({len(valid_df)} valid, {summary['rejected_rows']} rejected)",
            created_by=triggered_by,
        )
        db.add(dataset)
        db.flush()

        for _, row in valid_df.iterrows():
            lat = float(row["latitude"])
            lon = float(row["longitude"])
            region, _ = find_nearest_or_containing_region(db, lat, lon)
            obs_time_raw = row.get("observed_at")
            obs_time = (
                pd.to_datetime(obs_time_raw, utc=True).to_pydatetime()
                if pd.notna(obs_time_raw)
                else datetime.now(timezone.utc)
            )
            obs = EnvironmentalObservation(
                region_id=region.id if region else None,
                dataset_id=dataset.id,
                observed_at=obs_time,
                latitude=lat,
                longitude=lon,
                rainfall_mm=float(row["rainfall_mm"]) if pd.notna(row.get("rainfall_mm")) else None,
                rainfall_7d_mm=float(row["rainfall_7d_mm"]) if pd.notna(row.get("rainfall_7d_mm")) else None,
                temperature_c=float(row["temperature_c"]) if pd.notna(row.get("temperature_c")) else None,
                humidity_pct=float(row["humidity_pct"]) if pd.notna(row.get("humidity_pct")) else None,
                wind_speed_kmh=float(row["wind_speed_kmh"]) if pd.notna(row.get("wind_speed_kmh")) else None,
                pressure_hpa=float(row["pressure_hpa"]) if pd.notna(row.get("pressure_hpa")) else None,
                soil_moisture=float(row["soil_moisture"]) if pd.notna(row.get("soil_moisture")) else None,
                ndvi=float(row["ndvi"]) if pd.notna(row.get("ndvi")) else None,
                elevation_m=float(row["elevation_m"]) if pd.notna(row.get("elevation_m")) else None,
                slope_deg=float(row["slope_deg"]) if pd.notna(row.get("slope_deg")) else None,
                river_distance_m=float(row["river_distance_m"]) if pd.notna(row.get("river_distance_m")) else None,
                data_origin=str(row.get("data_origin", data_origin)),
                provenance_source=dataset_name,
            )
            db.add(obs)

        job.dataset_id = dataset.id
        job.status = "completed"
        job.records_ingested = len(valid_df)
        job.records_rejected = summary["rejected_rows"]
        job.validation_summary_json = summary
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dataset)
        db.refresh(job)
        return dataset, job
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def ingest_geojson_regions(
    db: Session,
    file_path: Path,
    dataset_name: str,
    triggered_by: str = "system",
) -> tuple[Dataset, IngestionJob]:
    job = IngestionJob(
        source_name=f"geojson:{file_path.name}",
        source_url=str(file_path),
        status="running",
        triggered_by=triggered_by,
    )
    db.add(job)
    db.flush()

    try:
        gdf = gpd.read_file(file_path)
        if gdf.crs is not None and str(gdf.crs) != "EPSG:4326":
            gdf = gdf.to_crs("EPSG:4326")

        checksum = compute_sha256(file_path)
        dataset = Dataset(
            name=dataset_name,
            version="v1.0",
            source_type="geojson_upload",
            data_origin="historical_analysis",
            license="Open / Uploaded GeoJSON",
            format="geojson",
            file_path=str(file_path),
            row_count=len(gdf),
            schema_json={"columns": [c for c in gdf.columns if c != "geometry"]},
            checksum_sha256=checksum,
            coverage_notes=f"Ingested {len(gdf)} vector features from GeoJSON.",
            created_by=triggered_by,
        )
        db.add(dataset)
        db.flush()

        ingested = 0
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue
            centroid = geom.centroid
            code = str(row.get("code") or f"GEO-{dataset.id}-{idx}")
            name = str(row.get("name") or f"Region {idx}")
            country = str(row.get("country") or "Unknown")
            existing = db.query(Region).filter(Region.code == code).first()
            if not existing:
                bounds = list(geom.bounds)
                db.add(
                    Region(
                        code=code,
                        name=name,
                        country=country,
                        admin_level=str(row.get("admin_level") or "custom_polygon"),
                        centroid_lat=round(float(centroid.y), 5),
                        centroid_lon=round(float(centroid.x), 5),
                        bbox_json=[round(float(b), 5) for b in bounds],
                        geometry_geojson=json.loads(gpd.GeoSeries([geom]).to_json())["features"][0]["geometry"],
                        area_sq_km=float(row.get("area_sq_km") or 0.0),
                        population=int(row.get("population") or 0),
                        elevation_mean_m=float(row.get("elevation_mean_m") or 0.0),
                        slope_mean_deg=float(row.get("slope_mean_deg") or 0.0),
                        land_cover_type=str(row.get("land_cover_type") or "mixed"),
                    )
                )
                ingested += 1

        job.dataset_id = dataset.id
        job.status = "completed"
        job.records_ingested = ingested
        job.validation_summary_json = {"features_parsed": len(gdf), "regions_added": ingested}
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dataset)
        db.refresh(job)
        return dataset, job
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def register_geotiff_dataset(
    db: Session,
    file_path: Path,
    dataset_name: str,
    triggered_by: str = "system",
) -> tuple[Dataset, IngestionJob]:
    job = IngestionJob(
        source_name=f"geotiff:{file_path.name}",
        source_url=str(file_path),
        status="running",
        triggered_by=triggered_by,
    )
    db.add(job)
    db.flush()

    try:
        with rasterio.open(file_path) as src:
            meta = {
                "crs": str(src.crs),
                "width": int(src.width),
                "height": int(src.height),
                "count": int(src.count),
                "bounds": [float(b) for b in src.bounds],
            }
        dataset = Dataset(
            name=dataset_name,
            version="v1.0",
            source_type="geotiff_raster",
            data_origin="historical_analysis",
            license="Open / Uploaded GeoTIFF",
            format="geotiff",
            file_path=str(file_path),
            row_count=meta["width"] * meta["height"],
            schema_json=meta,
            checksum_sha256=compute_sha256(file_path),
            coverage_notes=f"GeoTIFF raster {meta['width']}x{meta['height']} CRS={meta['crs']}",
            created_by=triggered_by,
        )
        db.add(dataset)
        db.flush()
        job.dataset_id = dataset.id
        job.status = "completed"
        job.records_ingested = 1
        job.validation_summary_json = meta
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dataset)
        db.refresh(job)
        return dataset, job
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def fetch_open_meteo_live_observation(
    db: Session,
    latitude: float,
    longitude: float,
    triggered_by: str = "system",
) -> dict[str, Any]:
    """
    Fetch live meteorological observations from Open-Meteo (free, no API key).
    Explicitly preserves null/missing fields if upstream omits them; fails cleanly if unreachable.
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,precipitation,surface_pressure,wind_speed_10m",
        "daily": "precipitation_sum",
        "past_days": 7,
        "forecast_days": 1,
        "timezone": "UTC",
    }
    job = IngestionJob(
        source_name="open_meteo_api",
        source_url=url,
        status="running",
        triggered_by=triggered_by,
    )
    db.add(job)
    db.flush()

    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()

        current = payload.get("current", {})
        daily_precip = payload.get("daily", {}).get("precipitation_sum", [])
        rain_7d = (
            round(float(sum(x for x in daily_precip if x is not None)), 2)
            if daily_precip
            else None
        )
        region, _ = find_nearest_or_containing_region(db, latitude, longitude)
        obs = EnvironmentalObservation(
            region_id=region.id if region else None,
            observed_at=datetime.now(timezone.utc),
            latitude=latitude,
            longitude=longitude,
            rainfall_mm=current.get("precipitation"),
            rainfall_7d_mm=rain_7d,
            temperature_c=current.get("temperature_2m"),
            humidity_pct=current.get("relative_humidity_2m"),
            wind_speed_kmh=current.get("wind_speed_10m"),
            pressure_hpa=current.get("surface_pressure"),
            elevation_m=payload.get("elevation"),
            data_origin="live_observation",
            provenance_source="Open-Meteo Public API",
        )
        db.add(obs)
        db.flush()

        job.status = "completed"
        job.records_ingested = 1
        job.validation_summary_json = {"source": "Open-Meteo", "elevation_m": payload.get("elevation")}
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(obs)
        return {
            "status": "ok",
            "source": "Open-Meteo Public API",
            "data_origin": "live_observation",
            "observation_id": obs.id,
            "data": {
                "temperature_c": obs.temperature_c,
                "humidity_pct": obs.humidity_pct,
                "rainfall_mm": obs.rainfall_mm,
                "rainfall_7d_mm": obs.rainfall_7d_mm,
                "wind_speed_kmh": obs.wind_speed_kmh,
                "pressure_hpa": obs.pressure_hpa,
                "elevation_m": obs.elevation_m,
            },
        }
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "status": "unavailable",
            "source": "Open-Meteo Public API",
            "data_origin": "live_observation",
            "error": str(exc),
            "note": "Live API unavailable; missing live data was NOT substituted with invented values.",
        }


def fetch_usgs_earthquakes_live(
    db: Session,
    min_magnitude: float = 4.5,
    limit: int = 20,
    triggered_by: str = "system",
) -> dict[str, Any]:
    """Fetch recent seismic events from USGS GeoJSON feed (free, no API key)."""
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"
    job = IngestionJob(
        source_name="usgs_earthquake_geojson",
        source_url=url,
        status="running",
        triggered_by=triggered_by,
    )
    db.add(job)
    db.flush()

    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            payload = resp.json()

        added = 0
        for feat in payload.get("features", [])[:limit]:
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [None, None, None])
            mag = props.get("mag")
            if coords[0] is None or coords[1] is None or (mag is not None and mag < min_magnitude):
                continue
            ext_id = str(feat.get("id"))
            if db.query(DisasterEvent).filter(DisasterEvent.external_id == ext_id).first():
                continue
            lon, lat = float(coords[0]), float(coords[1])
            region, _ = find_nearest_or_containing_region(db, lat, lon)
            sev = "critical" if (mag or 0) >= 6.5 else "high" if (mag or 0) >= 5.5 else "moderate"
            ts_ms = props.get("time") or 0
            occurred = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc)
            db.add(
                DisasterEvent(
                    external_id=ext_id,
                    hazard_type="earthquake",
                    title=str(props.get("title") or f"M{mag} Seismic Event"),
                    region_id=region.id if region else None,
                    latitude=lat,
                    longitude=lon,
                    occurred_at=occurred,
                    severity=sev,
                    magnitude_or_intensity=float(mag) if mag is not None else None,
                    data_origin="live_observation",
                    source_name="USGS Earthquake Hazards Program",
                    description=f"Depth {coords[2]} km; place: {props.get('place', 'unknown')}",
                )
            )
            added += 1

        job.status = "completed"
        job.records_ingested = added
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "ok", "source": "USGS GeoJSON Feed", "events_added": added}
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "unavailable", "source": "USGS GeoJSON Feed", "error": str(exc)}
