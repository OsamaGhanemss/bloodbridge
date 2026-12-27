"""Notification helper services (FR-05, FR-07, FR-08, FR-12)."""

from apps.accounts.models import User
from apps.notifications.models import Notification
from bloodbridge.clock import get_now


def notify_user(user: User, kind: str, message: str) -> Notification:
    return Notification.objects.create(
        user=user,
        kind=kind,
        message=message,
        created_at=get_now(),
    )


def notify_role(role: str, kind: str, message: str) -> list[Notification]:
    now = get_now()
    users = list(User.objects.filter(role=role, is_active=True))
    return [
        Notification.objects.create(user=u, kind=kind, message=message, created_at=now)
        for u in users
    ]


def log_donor_reminder(donor_id: int, message: str, dedup_key: str) -> Notification | None:
    """Write a single logged reminder per donor per eligibility date (FR-12)."""
    notification, created = Notification.objects.get_or_create(
        dedup_key=dedup_key,
        defaults={
            "donor_id": donor_id,
            "kind": "donor_reminder",
            "message": message,
            "created_at": get_now(),
        },
    )
    return notification if created else None
