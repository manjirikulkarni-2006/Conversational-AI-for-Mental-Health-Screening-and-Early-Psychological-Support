from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.database.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    actor_user_id: Optional[int],
    action: str,
    resource_type: str,
    resource_id: Optional[int] = None,
    target_user_id: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """Persist an audit log entry for sensitive sharing or authorization operations."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
    )
    db.add(entry)
    return entry
