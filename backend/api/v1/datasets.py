from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, require_roles
from backend.core.config import get_settings
from backend.core.logging import request_id_ctx
from backend.db.session import get_db
from backend.models.entities import Dataset, IngestionJob, User
from backend.schemas.common import DatasetOut, IngestionJobOut
from backend.services.audit_service import record_audit_log
from backend.services.ingestion_service import (
    ALLOWED_UPLOAD_EXTENSIONS,
    ingest_csv_file,
    ingest_geojson_regions,
    register_geotiff_dataset,
)

router = APIRouter(prefix="/datasets", tags=["Datasets & Ingestion"])


def _safe_filename(filename: str) -> str:
    base = Path(filename).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)


@router.get("", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    return [
        DatasetOut.model_validate(d)
        for d in db.query(Dataset).order_by(desc(Dataset.created_at)).all()
    ]


@router.get("/jobs", response_model=list[IngestionJobOut])
def list_ingestion_jobs(db: Session = Depends(get_db)):
    return [
        IngestionJobOut.model_validate(j)
        for j in db.query(IngestionJob).order_by(desc(IngestionJob.started_at)).limit(100).all()
    ]


@router.post("/upload")
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    dataset_name: str = Form(...),
    version: str = Form("v1.0"),
    data_origin: str = Form("historical_analysis"),
    license_name: str = Form("Open / Uploaded"),
    user: User = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported extension '{ext}'. Allowed: {sorted(ALLOWED_UPLOAD_EXTENSIONS)}",
        )

    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read()
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB upload limit.",
        )

    safe_name = _safe_filename(file.filename)
    dest_path = settings.upload_path / safe_name
    dest_path.write_bytes(content)

    try:
        if ext == ".csv":
            ds, job = ingest_csv_file(
                db,
                dest_path,
                dataset_name=dataset_name,
                version=version,
                data_origin=data_origin,
                license_name=license_name,
                triggered_by=user.username,
            )
        elif ext in (".geojson", ".json"):
            ds, job = ingest_geojson_regions(
                db, dest_path, dataset_name=dataset_name, triggered_by=user.username
            )
        elif ext in (".tif", ".tiff"):
            ds, job = register_geotiff_dataset(
                db, dest_path, dataset_name=dataset_name, triggered_by=user.username
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="Use /api/v1/models/satellite/classify for standalone PNG image inference.",
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    record_audit_log(
        db,
        action="datasets.upload",
        username=user.username,
        user_id=user.id,
        resource_type="dataset",
        resource_id=str(ds.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
        status_code=200,
    )
    return {
        "dataset": DatasetOut.model_validate(ds),
        "ingestion_job": IngestionJobOut.model_validate(job),
    }
