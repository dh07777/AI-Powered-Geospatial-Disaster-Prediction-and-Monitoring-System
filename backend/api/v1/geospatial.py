from __future__ import annotations

from pathlib import Path

import folium
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.db.session import get_db
from backend.models.entities import Dataset, DisasterEvent, Region
from backend.schemas.common import RegionOut
from backend.services.geospatial_service import (
    cluster_disaster_events_dbscan,
    get_risk_heatmap_points,
    inspect_geotiff_raster,
    proximity_analysis,
    spatial_join_events_to_regions,
)

router = APIRouter(prefix="/geospatial", tags=["Geospatial Intelligence"])


@router.get("/regions", response_model=list[RegionOut])
def list_regions(country: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Region)
    if country:
        q = q.filter(Region.country == country)
    return [RegionOut.model_validate(r) for r in q.order_by(Region.name.asc()).all()]


@router.get("/regions/{region_id}", response_model=RegionOut)
def get_region(region_id: int, db: Session = Depends(get_db)):
    region = db.query(Region).filter(Region.id == region_id).first()
    if not region:
        raise HTTPException(status_code=404, detail="Region not found.")
    return RegionOut.model_validate(region)


@router.get("/search")
def search_by_coordinates(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_km: float = Query(default=250.0, ge=5.0, le=3000.0),
    db: Session = Depends(get_db),
):
    return proximity_analysis(db, latitude=lat, longitude=lon, radius_km=radius_km)


@router.get("/clusters")
def get_dbscan_clusters(
    hazard_type: str | None = None,
    eps_km: float = Query(default=180.0, ge=5.0, le=2000.0),
    min_samples: int = Query(default=2, ge=2, le=20),
    db: Session = Depends(get_db),
):
    return cluster_disaster_events_dbscan(
        db, hazard_type=hazard_type, eps_km=eps_km, min_samples=min_samples
    )


@router.get("/spatial-join")
def get_spatial_join(db: Session = Depends(get_db)):
    return {"regions": spatial_join_events_to_regions(db)}


@router.get("/heatmap")
def get_heatmap(hazard_type: str | None = None, db: Session = Depends(get_db)):
    points = get_risk_heatmap_points(db, hazard_type=hazard_type)
    return {"count": len(points), "points": points}


@router.get("/rasters")
def inspect_available_rasters(db: Session = Depends(get_db)):
    geotiff_datasets = db.query(Dataset).filter(Dataset.format == "geotiff").all()
    results = []
    for ds in geotiff_datasets:
        try:
            meta = inspect_geotiff_raster(ds.file_path)
            results.append({"dataset_id": ds.id, "name": ds.name, **meta})
        except Exception as exc:
            results.append({"dataset_id": ds.id, "name": ds.name, "error": str(exc)})
    return {"rasters": results}


@router.get("/folium-map", response_class=HTMLResponse)
def render_folium_map(
    hazard_type: str | None = None,
    db: Session = Depends(get_db),
):
    """Generate an interactive Folium map HTML snapshot with regions, disasters, and risk layers."""
    m = folium.Map(location=[20.0, 20.0], zoom_start=2, tiles="OpenStreetMap")
    for reg in db.query(Region).all():
        folium.CircleMarker(
            location=[reg.centroid_lat, reg.centroid_lon],
            radius=6,
            color="#38bdf8",
            fill=True,
            popup=f"<b>{reg.name}</b> ({reg.country})<br>Elev: {reg.elevation_mean_m}m | Pop: {reg.population:,}",
        ).add_to(m)

    q = db.query(DisasterEvent)
    if hazard_type:
        q = q.filter(DisasterEvent.hazard_type == hazard_type)
    for ev in q.limit(100).all():
        color = "#ef4444" if ev.severity == "critical" else "#f97316" if ev.severity == "high" else "#eab308"
        folium.CircleMarker(
            location=[ev.latitude, ev.longitude],
            radius=5,
            color=color,
            fill=True,
            popup=f"<b>{ev.title}</b><br>{ev.hazard_type} ({ev.severity})<br>Origin: {ev.data_origin}",
        ).add_to(m)

    return HTMLResponse(content=m._repr_html_())
