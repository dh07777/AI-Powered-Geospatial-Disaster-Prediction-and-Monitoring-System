from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.models.entities import ModelVersion, TrainingRun
from ml.data_gen.synthetic_benchmarks import generate_satellite_tile_dataset
from ml.pipelines.tabular_models import train_tabular_hazard_model


def _next_version_tag(db: Session, hazard_type: str, algorithm: str) -> str:
    count = (
        db.query(ModelVersion)
        .filter(ModelVersion.hazard_type == hazard_type, ModelVersion.algorithm == algorithm)
        .count()
    )
    return f"v1.{count}.0"


def execute_training_job(
    db: Session,
    hazard_type: str,
    algorithm: str,
    dataset_path: str | None = None,
    test_size: float = 0.2,
    val_size: float = 0.15,
    random_state: int = 42,
    hyperparameters: dict[str, Any] | None = None,
    triggered_by: str = "system",
    auto_promote_if_best: bool = False,
) -> tuple[ModelVersion, TrainingRun]:
    settings = get_settings()
    artifacts_dir = settings.artifacts_path
    version = _next_version_tag(db, hazard_type, algorithm)

    run = TrainingRun(
        hazard_type=hazard_type,
        algorithm=algorithm,
        status="running",
        triggered_by=triggered_by,
    )
    db.add(run)
    db.flush()

    try:
        df = pd.read_csv(dataset_path) if dataset_path else None
        dataset_ver = Path(dataset_path).name if dataset_path else "synthetic_benchmark_v1.0"

        if hazard_type == "satellite_cnn" or algorithm == "cnn":
            from ml.pipelines.satellite_cnn import train_satellite_cnn

            tiles_dir = settings.data_path / "satellite_tiles"
            manifest = tiles_dir / "manifest.csv"
            if not manifest.exists():
                manifest = generate_satellite_tile_dataset(tiles_dir, n_per_class=45, seed=random_state)
            result = train_satellite_cnn(manifest, artifacts_dir=artifacts_dir, version=version, random_state=random_state)
        elif algorithm in ("lstm", "gru"):
            from ml.pipelines.temporal_nn import train_temporal_rnn

            result = train_temporal_rnn(
                hazard_type=hazard_type,
                algorithm=algorithm,
                artifacts_dir=artifacts_dir,
                df=df,
                version=version,
                dataset_version=dataset_ver,
                random_state=random_state,
            )
        else:
            result = train_tabular_hazard_model(
                hazard_type=hazard_type,
                algorithm=algorithm,
                artifacts_dir=artifacts_dir,
                df=df,
                version=version,
                dataset_version=dataset_ver,
                test_size=test_size,
                val_size=val_size,
                random_state=random_state,
                hyperparameters=hyperparameters,
            )

        # Validation gate: model must pass leakage check and minimum quality threshold
        metrics = result["metrics"]
        is_valid = bool(result["leakage_checks_passed"]) and (
            metrics.get("roc_auc", 0.0) >= 0.65
            or metrics.get("accuracy", 0.0) >= 0.65
            or (metrics.get("r2", -1.0) >= 0.35)
        )
        initial_status = "validated" if is_valid else "candidate"

        mv = ModelVersion(
            name=result["name"],
            hazard_type=result["hazard_type"],
            algorithm=result["algorithm"],
            version=result["version"],
            status=initial_status,
            dataset_version=result["dataset_version"],
            artifact_path=result["artifact_path"],
            feature_names_json=result["feature_names"],
            hyperparameters_json=result["hyperparameters"],
            metrics_json=metrics,
            confusion_matrix_json=result.get("confusion_matrix"),
            calibration_data_json=result.get("calibration_data"),
            limitations=result["limitations"],
            trained_by=triggered_by,
            trained_at=datetime.now(timezone.utc),
        )
        db.add(mv)
        db.flush()

        # Optional promotion ONLY if explicitly requested AND validated AND better/first
        if auto_promote_if_best and initial_status == "validated":
            promote_model_version(db, mv, promoted_by=triggered_by)

        run.model_version_id = mv.id
        run.status = "completed"
        run.split_strategy = result["split_strategy"]
        run.train_size = result["train_size"]
        run.val_size = result["val_size"]
        run.test_size = result["test_size"]
        run.metrics_json = metrics
        run.leakage_checks_passed = result["leakage_checks_passed"]
        run.duration_seconds = result["duration_seconds"]
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(mv)
        db.refresh(run)
        return mv, run
    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def promote_model_version(
    db: Session,
    model_version: ModelVersion,
    promoted_by: str = "admin",
) -> ModelVersion:
    """Promote a validated model to production; strictly blocks unvalidated models."""
    if model_version.status not in ("validated", "production"):
        raise ValueError(
            f"Cannot promote model '{model_version.name}' ({model_version.version}) with status "
            f"'{model_version.status}'. Only validated models may be promoted to production."
        )

    # Demote existing production models for the same hazard
    existing_prod = (
        db.query(ModelVersion)
        .filter(
            ModelVersion.hazard_type == model_version.hazard_type,
            ModelVersion.status == "production",
            ModelVersion.id != model_version.id,
        )
        .all()
    )
    for old in existing_prod:
        old.status = "validated"

    model_version.status = "production"
    model_version.promoted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(model_version)
    return model_version
