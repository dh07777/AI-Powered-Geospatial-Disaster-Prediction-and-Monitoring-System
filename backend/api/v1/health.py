from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.db.session import get_db
from backend.models.entities import ModelVersion

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    prod_models = db.query(ModelVersion).filter(ModelVersion.status == "production").count()
    validated_models = db.query(ModelVersion).filter(ModelVersion.status == "validated").count()

    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": "sqlite_connected" if db_ok else "error",
        "production_models": prod_models,
        "validated_models": validated_models,
        "operational_early_warning_claim": False,
        "notice": (
            "GeoSentinel AI provides analytical risk assessment and research modeling; "
            "it is not an official government early-warning system."
        ),
    }
