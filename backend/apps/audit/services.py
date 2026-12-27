"""Audit logging service (always call inside the same transaction as the business action)."""

from apps.audit.models import AuditEntry
from bloodbridge.clock import get_now


def record_audit(
    actor,
    action: str,
    target_type: str,
    target_id: str | int,
    details: dict | None = None,
) -> AuditEntry:
    """Create an immutable audit entry. Never pass donor health data in ``details``."""
    actor_id = actor.id if actor is not None else None
    actor_username = actor.username if actor is not None else "system"
    return AuditEntry.objects.create(
        actor_id=actor_id,
        actor_username=actor_username,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details or {},
        timestamp=get_now(),
    )
