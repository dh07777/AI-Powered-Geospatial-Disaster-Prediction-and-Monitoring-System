from __future__ import annotations

from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pyproj
import rasterio
from shapely.geometry import Point, shape
from sklearn.cluster import DBSCAN
from sqlalchemy.orm import Session

from backend.models.entities import DisasterEvent, Prediction, Region

_GEOD = pyproj.Geod(ellps="WGS84")


def geodesic_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    _, _, dist_m = _GEOD.inv(lon1, lat1, lon2, lat2)
    return float(dist_m) / 1000.0


def find_nearest_or_containing_region(
    db: Session,
    latitude: float,
    longitude: float,
) -> tuple[Region | None, float]:
    regions = db.query(Region).all()
    if not regions:
        return None, 0.0

    pt = Point(longitude, latitude)
    best_region: Region | None = None
    best_dist = float("inf")

    for region in regions:
        if region.geometry_geojson:
            try:
                poly = shape(region.geometry_geojson)
                if poly.contains(pt):
                    return region, 0.0
            except Exception:
                pass
        dist_km = geodesic_distance_km(latitude, longitude, region.centroid_lat, region.centroid_lon)
        if dist_km < best_dist:
            best_dist = dist_km
            best_region = region

    return best_region, round(best_dist, 2)


def cluster_disaster_events_dbscan(
    db: Session,
    hazard_type: str | None = None,
    eps_km: float = 120.0,
    min_samples: int = 2,
) -> dict[str, Any]:
    query = db.query(DisasterEvent)
    if hazard_type:
        query = query.filter(DisasterEvent.hazard_type == hazard_type)
    events = query.all()

    if len(events) < min_samples:
        return {
            "clusters": [],
            "noise_count": len(events),
            "total_events": len(events),
            "eps_km": eps_km,
            "min_samples": min_samples,
        }

    coords_rad = np.radians([[e.latitude, e.longitude] for e in events])
    eps_rad = eps_km / 6371.0088
    dbscan = DBSCAN(eps=eps_rad, min_samples=min_samples, metric="haversine")
    labels = dbscan.fit_predict(coords_rad)

    clusters_map: dict[int, list[DisasterEvent]] = {}
    noise_count = 0
    for ev, lbl in zip(events, labels):
        if lbl == -1:
            noise_count += 1
        else:
            clusters_map.setdefault(int(lbl), []).append(ev)

    clusters: list[dict[str, Any]] = []
    for cid, grp in sorted(clusters_map.items()):
        lats = [e.latitude for e in grp]
        lons = [e.longitude for e in grp]
        hazards = sorted({e.hazard_type for e in grp})
        severities = [e.severity for e in grp]
        clusters.append(
            {
                "cluster_id": cid,
                "event_count": len(grp),
                "centroid_lat": round(float(np.mean(lats)), 4),
                "centroid_lon": round(float(np.mean(lons)), 4),
                "hazard_types": hazards,
                "critical_or_high_count": sum(1 for s in severities if s in ("high", "critical")),
                "event_ids": [e.id for e in grp],
            }
        )

    return {
        "clusters": clusters,
        "noise_count": noise_count,
        "total_events": len(events),
        "eps_km": eps_km,
        "min_samples": min_samples,
    }


def spatial_join_events_to_regions(db: Session) -> list[dict[str, Any]]:
    regions = db.query(Region).all()
    events = db.query(DisasterEvent).all()
    if not regions:
        return []

    region_rows = [
        {
            "region_id": r.id,
            "code": r.code,
            "name": r.name,
            "country": r.country,
            "geometry": shape(r.geometry_geojson) if r.geometry_geojson else Point(r.centroid_lon, r.centroid_lat).buffer(0.25),
        }
        for r in regions
    ]
    gdf_regions = gpd.GeoDataFrame(region_rows, crs="EPSG:4326")

    if not events:
        return [
            {
                "region_id": r.id,
                "code": r.code,
                "name": r.name,
                "country": r.country,
                "joined_event_count": 0,
                "hazards": [],
            }
            for r in regions
        ]

    event_rows = [
        {
            "event_id": e.id,
            "hazard_type": e.hazard_type,
            "severity": e.severity,
            "geometry": Point(e.longitude, e.latitude),
        }
        for e in events
    ]
    gdf_events = gpd.GeoDataFrame(event_rows, crs="EPSG:4326")
    joined = gpd.sjoin(gdf_events, gdf_regions, how="inner", predicate="within")

    summary: dict[int, dict[str, Any]] = {
        r.id: {
            "region_id": r.id,
            "code": r.code,
            "name": r.name,
            "country": r.country,
            "joined_event_count": 0,
            "hazards": set(),
        }
        for r in regions
    }
    for _, row in joined.iterrows():
        rid = int(row["region_id"])
        summary[rid]["joined_event_count"] += 1
        summary[rid]["hazards"].add(row["hazard_type"])

    return [
        {**item, "hazards": sorted(item["hazards"])}
        for item in summary.values()
    ]


def proximity_analysis(
    db: Session,
    latitude: float,
    longitude: float,
    radius_km: float = 250.0,
) -> dict[str, Any]:
    events = db.query(DisasterEvent).all()
    nearby_events = []
    for ev in events:
        dist = geodesic_distance_km(latitude, longitude, ev.latitude, ev.longitude)
        if dist <= radius_km:
            nearby_events.append(
                {
                    "id": ev.id,
                    "title": ev.title,
                    "hazard_type": ev.hazard_type,
                    "severity": ev.severity,
                    "distance_km": round(dist, 2),
                    "occurred_at": ev.occurred_at.isoformat(),
                    "data_origin": ev.data_origin,
                }
            )
    nearby_events.sort(key=lambda x: x["distance_km"])
    nearest_region, reg_dist = find_nearest_or_containing_region(db, latitude, longitude)
    return {
        "query_point": {"latitude": latitude, "longitude": longitude, "radius_km": radius_km},
        "nearest_region": (
            {
                "id": nearest_region.id,
                "code": nearest_region.code,
                "name": nearest_region.name,
                "country": nearest_region.country,
                "distance_km": reg_dist,
                "elevation_mean_m": nearest_region.elevation_mean_m,
                "slope_mean_deg": nearest_region.slope_mean_deg,
                "population": nearest_region.population,
            }
            if nearest_region
            else None
        ),
        "nearby_events_count": len(nearby_events),
        "nearby_events": nearby_events[:50],
    }


def inspect_geotiff_raster(file_path: str | Path) -> dict[str, Any]:
    """Read real metadata and summary statistics from a GeoTIFF file via Rasterio."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"GeoTIFF file not found: {path}")

    with rasterio.open(path) as src:
        band1 = src.read(1, masked=True)
        valid = band1.compressed()
        stats = (
            {
                "min": round(float(np.min(valid)), 4),
                "max": round(float(np.max(valid)), 4),
                "mean": round(float(np.mean(valid)), 4),
                "std": round(float(np.std(valid)), 4),
            }
            if len(valid) > 0
            else {"min": None, "max": None, "mean": None, "std": None}
        )
        return {
            "file_name": path.name,
            "driver": src.driver,
            "crs": str(src.crs),
            "width": int(src.width),
            "height": int(src.height),
            "band_count": int(src.count),
            "bounds": {
                "left": round(float(src.bounds.left), 5),
                "bottom": round(float(src.bounds.bottom), 5),
                "right": round(float(src.bounds.right), 5),
                "top": round(float(src.bounds.top), 5),
            },
            "band1_stats": stats,
        }


def get_risk_heatmap_points(
    db: Session,
    hazard_type: str | None = None,
) -> list[dict[str, Any]]:
    query = db.query(Prediction)
    if hazard_type:
        query = query.filter(Prediction.hazard_type == hazard_type)
    preds = query.order_by(Prediction.created_at.desc()).limit(500).all()

    return [
        {
            "id": p.id,
            "region_id": p.region_id,
            "hazard_type": p.hazard_type,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "intensity": round(float(p.probability), 4),
            "risk_score": round(float(p.risk_score), 2),
            "risk_category": p.risk_category,
            "data_origin": p.data_origin,
        }
        for p in preds
    ]
