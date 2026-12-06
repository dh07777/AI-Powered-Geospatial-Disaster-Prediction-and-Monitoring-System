from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.models.entities import AuditLog


def record_audit_log(
    db: Session,
    action: str,
    username: str = "system",
    user_id: int | None = None,
    resource_type: str = "",
    resource_id: str = "",
    request_id: str = "",
    ip_address: str = "",
    status_code: int = 200,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        username=username,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        request_id=request_id,
        ip_address=ip_address,
        status_code=status_code,
        details_json=details or {},
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    db.commit()
    return entry
