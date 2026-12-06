from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.api.deps import get_client_ip, require_roles
from backend.core.config import get_settings
from backend.core.logging import request_id_ctx
from backend.db.session import get_db
from backend.models.entities import ModelVersion, TrainingRun, User
from backend.schemas.common import ModelVersionOut, TrainModelRequest
from backend.services.audit_service import record_audit_log
from backend.services.model_service import execute_training_job, promote_model_version

router = APIRouter(prefix="/models", tags=["Model Registry & Governance"])


@router.get("", response_model=list[ModelVersionOut])
def list_models(
    hazard_type: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(ModelVersion)
    if hazard_type:
        q = q.filter(ModelVersion.hazard_type == hazard_type)
    if status:
        q = q.filter(ModelVersion.status == status)
    return [ModelVersionOut.model_validate(m) for m in q.order_by(desc(ModelVersion.trained_at)).all()]


@router.get("/training-runs")
def list_training_runs(db: Session = Depends(get_db)):
    runs = db.query(TrainingRun).order_by(desc(TrainingRun.started_at)).limit(100).all()
    return [
        {
            "id": r.id,
            "model_version_id": r.model_version_id,
            "hazard_type": r.hazard_type,
            "algorithm": r.algorithm,
            "status": r.status,
            "split_strategy": r.split_strategy,
            "train_size": r.train_size,
            "val_size": r.val_size,
            "test_size": r.test_size,
            "metrics": r.metrics_json,
            "leakage_checks_passed": r.leakage_checks_passed,
            "duration_seconds": r.duration_seconds,
            "error_message": r.error_message,
            "started_at": r.started_at,
            "completed_at": r.completed_at,
            "triggered_by": r.triggered_by,
        }
        for r in runs
    ]


@router.get("/compare")
def compare_models(hazard_type: str | None = None, db: Session = Depends(get_db)):
    q = db.query(ModelVersion)
    if hazard_type:
        q = q.filter(ModelVersion.hazard_type == hazard_type)
    models = q.order_by(ModelVersion.hazard_type.asc(), desc(ModelVersion.trained_at)).all()
    return {
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "hazard_type": m.hazard_type,
                "algorithm": m.algorithm,
                "version": m.version,
                "status": m.status,
                "metrics": m.metrics_json,
                "confusion_matrix": m.confusion_matrix_json,
                "calibration_data": m.calibration_data_json,
                "trained_at": m.trained_at,
            }
            for m in models
        ]
    }


@router.post("/train")
def trigger_training(
    payload: TrainModelRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
):
    try:
        mv, run = execute_training_job(
            db=db,
            hazard_type=payload.hazard_type,
            algorithm=payload.algorithm,
            dataset_path=payload.dataset_path,
            test_size=payload.test_size,
            val_size=payload.val_size,
            random_state=payload.random_state,
            hyperparameters=payload.hyperparameters,
            triggered_by=user.username,
            auto_promote_if_best=False,  # Governance rule: never auto-promote without manual review
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record_audit_log(
        db,
        action="models.train",
        username=user.username,
        user_id=user.id,
        resource_type="model_version",
        resource_id=str(mv.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
        details={"hazard_type": payload.hazard_type, "algorithm": payload.algorithm},
    )
    return {
        "model": ModelVersionOut.model_validate(mv),
        "training_run_id": run.id,
        "message": "Training completed. Review evaluation metrics before manual promotion to production.",
    }


@router.post("/{model_id}/promote", response_model=ModelVersionOut)
def promote_model(
    model_id: int,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    mv = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not mv:
        raise HTTPException(status_code=404, detail="Model version not found.")
    try:
        promoted = promote_model_version(db, mv, promoted_by=user.username)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record_audit_log(
        db,
        action="models.promote",
        username=user.username,
        user_id=user.id,
        resource_type="model_version",
        resource_id=str(promoted.id),
        request_id=request_id_ctx.get("-"),
        ip_address=get_client_ip(request),
    )
    return ModelVersionOut.model_validate(promoted)


@router.get("/satellite/samples")
def list_sample_satellite_tiles():
    settings = get_settings()
    manifest = settings.data_path / "satellite_tiles" / "manifest.csv"
    if not manifest.exists():
        return {"tiles": [], "note": "No labeled satellite tile manifest generated yet."}
    import pandas as pd

    df = pd.read_csv(manifest)
    samples = df.groupby("label").head(3).to_dict(orient="records")
    return {"tiles": samples}


@router.post("/satellite/classify")
async def classify_satellite_patch(
    file: UploadFile | None = File(default=None),
    sample_path: str | None = None,
    db: Session = Depends(get_db),
):
    mv = (
        db.query(ModelVersion)
        .filter(ModelVersion.hazard_type == "satellite_cnn", ModelVersion.status.in_(["production", "validated"]))
        .order_by(desc(ModelVersion.trained_at))
        .first()
    )
    if not mv:
        raise HTTPException(
            status_code=400,
            detail="No validated satellite_cnn model found. Train satellite_cnn with labeled tiles first.",
        )

    settings = get_settings()
    if file is not None and file.filename:
        ext = Path(file.filename).suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
            raise HTTPException(status_code=400, detail="Only PNG, JPEG, or GeoTIFF image patches are allowed.")
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file.filename).name)
        dest = settings.upload_path / safe_name
        dest.write_bytes(await file.read())
        target_path = dest
    elif sample_path:
        resolved = Path(sample_path).resolve()
        data_root = settings.data_path.resolve()
        if not str(resolved).startswith(str(data_root)) or not resolved.exists():
            raise HTTPException(status_code=400, detail="Invalid sample tile path.")
        target_path = resolved
    else:
        raise HTTPException(status_code=400, detail="Provide an uploaded patch file or sample_path.")

    from ml.pipelines.satellite_cnn import classify_satellite_image

    result = classify_satellite_image(mv.artifact_path, target_path)
    return {"model_version": mv.version, "image_name": target_path.name, **result}
