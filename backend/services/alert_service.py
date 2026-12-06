from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Optional

from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.models.entities import Alert, Anomaly, Prediction, Region, SystemSetting

logger = logging.getLogger(__name__)

NOTICE_CLASSIFICATION = "ANALYTICAL_RISK_NOTIFICATION"
NOTICE_DISCLAIMER = (
    "[Analytical Risk Notification — Not a government-issued emergency warning] "
)


def get_alert_rules(db: Session) -> dict:
    setting = db.query(SystemSetting).filter(SystemSetting.key == "alert_rules").first()
    if setting and isinstance(setting.value_json, dict):
        return setting.value_json
    return {
        "auto_alert_min_probability": 0.72,
        "anomaly_severity_trigger": "high",
        "email_notifications_enabled": False,
    }


def _try_send_smtp_email(subject: str, body: str, recipient: Optional[str] = None) -> bool:
    settings = get_settings()
    if not settings.SMTP_ENABLED or not settings.SMTP_HOST:
        return False
    to_addr = recipient or settings.SMTP_FROM_EMAIL
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[GeoSentinel AI Analytical Alert] {subject}"
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_addr
        msg.set_content(f"{NOTICE_DISCLAIMER}\n\n{body}")

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("SMTP dispatch failed: %s", exc)
        return False


def maybe_create_prediction_alert(
    db: Session,
    prediction: Prediction,
    region: Region | None = None,
) -> Alert | None:
    rules = get_alert_rules(db)
    threshold = float(rules.get("auto_alert_min_probability", 0.72))
    if prediction.probability < threshold:
        return None

    severity = "critical" if prediction.probability >= 0.85 else "high"
    region_label = f"{region.name} ({region.country})" if region else f"({prediction.latitude:.2f}, {prediction.longitude:.2f})"
    title = f"Elevated {prediction.hazard_type.replace('_', ' ').title()} Risk — {region_label}"
    message = (
        f"{NOTICE_DISCLAIMER}"
        f"Model calibrated probability reached {prediction.probability * 100:.1f}% "
        f"(risk score {prediction.risk_score:.1f}/100, threshold {threshold * 100:.0f}%). "
        f"Data origin: {prediction.data_origin}."
    )
    email_sent = False
    if rules.get("email_notifications_enabled"):
        email_sent = _try_send_smtp_email(title, message)

    alert = Alert(
        region_id=prediction.region_id,
        prediction_id=prediction.id,
        hazard_type=prediction.hazard_type,
        severity=severity,
        title=title,
        message=message,
        notice_classification=NOTICE_CLASSIFICATION,
        threshold_used=threshold,
        metric_value=round(float(prediction.probability), 4),
        status="active",
        email_sent=email_sent,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def create_anomaly_alert(
    db: Session,
    anomaly: Anomaly,
    region: Region | None = None,
) -> Alert | None:
    if anomaly.severity not in ("high", "critical"):
        return None

    region_label = f"{region.name}" if region else f"Region #{anomaly.region_id or 'Unassigned'}"
    title = f"Environmental Anomaly ({anomaly.metric_name}) — {region_label}"
    message = (
        f"{NOTICE_DISCLAIMER}"
        f"{anomaly.description} Detector: {anomaly.detector_type}. Data origin: {anomaly.data_origin}."
    )
    alert = Alert(
        region_id=anomaly.region_id,
        anomaly_id=anomaly.id,
        hazard_type="environmental_anomaly",
        severity=anomaly.severity,
        title=title,
        message=message,
        notice_classification=NOTICE_CLASSIFICATION,
        threshold_used=2.5,
        metric_value=float(anomaly.anomaly_score),
        status="active",
        email_sent=False,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def acknowledge_alert(db: Session, alert: Alert, username: str) -> Alert:
    alert.status = "acknowledged"
    alert.acknowledged_by = username
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    return alert


def resolve_alert(db: Session, alert: Alert, username: str, note: str | None = None) -> Alert:
    alert.status = "resolved"
    alert.resolved_by = username
    alert.resolved_at = datetime.now(timezone.utc)
    alert.resolution_note = note or "Resolved after analyst review."
    db.commit()
    db.refresh(alert)
    return alert
