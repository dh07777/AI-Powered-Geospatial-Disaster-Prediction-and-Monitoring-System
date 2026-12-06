from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.v1 import (
    alerts,
    analytics,
    anomalies,
    auth,
    datasets,
    disasters,
    environment,
    geospatial,
    health,
    models,
    predictions,
)
from backend.core.config import get_settings
from backend.core.exceptions import GeoSentinelError
from backend.core.logging import request_id_ctx, setup_logging
from backend.core.rate_limiter import InMemoryRateLimiter
from backend.db.init_db import init_db
from backend.db.session import SessionLocal

settings = get_settings()
setup_logging(debug=settings.DEBUG)
logger = logging.getLogger("geosentinel.api")
rate_limiter = InMemoryRateLimiter(max_requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db = SessionLocal()
    try:
        init_db(db)
    finally:
        db.close()
    logger.info("GeoSentinel AI backend initialized.")
    yield
    logger.info("GeoSentinel AI backend shutting down.")


app = FastAPI(
    title="GeoSentinel AI API",
    version="1.0.0",
    description=(
        "AI-Powered Geospatial Disaster Prediction, Risk Assessment, Explainable AI, "
        "Anomaly Detection, and Monitoring Platform."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_and_rate_limit(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    client_ip = request.client.host if request.client else "unknown"

    allowed, retry_after = rate_limiter.is_allowed(client_ip)
    if not allowed:
        request_id_ctx.reset(token)
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Retry later.", "request_id": req_id},
            headers={"Retry-After": str(retry_after), "X-Request-ID": req_id},
        )

    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.exception("Unhandled server exception", extra={"path": request.url.path, "method": request.method})
        request_id_ctx.reset(token)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": req_id, "error": str(exc) if settings.DEBUG else "unexpected_error"},
            headers={"X-Request-ID": req_id},
        )

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    response.headers["X-Request-ID"] = req_id
    logger.info(
        "request_completed",
        extra={
            "path": request.url.path,
            "method": request.method,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    request_id_ctx.reset(token)
    return response


@app.exception_handler(GeoSentinelError)
async def geosentinel_exception_handler(_request: Request, exc: GeoSentinelError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "request_id": request_id_ctx.get("-")},
    )


prefix = settings.API_V1_PREFIX
app.include_router(health.router, prefix=prefix)
app.include_router(auth.router, prefix=prefix)
app.include_router(disasters.router, prefix=prefix)
app.include_router(predictions.router, prefix=prefix)
app.include_router(geospatial.router, prefix=prefix)
app.include_router(environment.router, prefix=prefix)
app.include_router(anomalies.router, prefix=prefix)
app.include_router(alerts.router, prefix=prefix)
app.include_router(datasets.router, prefix=prefix)
app.include_router(models.router, prefix=prefix)
app.include_router(analytics.router, prefix=prefix)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "docs": "/docs",
        "health": f"{prefix}/health",
    }
