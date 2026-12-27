"""Insert-only AuditEntry model (FR-16, PMP 12.1)."""

from django.db import models


class AuditEntryQuerySet(models.QuerySet):
    """Prevents bulk update or delete on audit log entries."""

    def update(self, **kwargs):
        raise PermissionError("Audit log entries are insert-only and cannot be modified.")

    def delete(self):
        raise PermissionError("Audit log entries are insert-only and cannot be deleted.")


class AuditEntry(models.Model):
    """Immutable audit log entry written in the same transaction as the business action."""

    actor_id = models.IntegerField(null=True, blank=True)
    actor_username = models.CharField(max_length=150, default="system")
    action = models.CharField(max_length=64, db_index=True)
    target_type = models.CharField(max_length=64, db_index=True)
    target_id = models.CharField(max_length=64, db_index=True)
    details = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(db_index=True)

    objects = AuditEntryQuerySet.as_manager()

    class Meta:
        db_table = "bb_audit_entry"
        ordering = ["-timestamp", "-id"]
        indexes = [
            models.Index(fields=["target_type", "target_id"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("Audit log entries are insert-only and cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Audit log entries are insert-only and cannot be deleted.")

    def __str__(self) -> str:
        return (
            f"{self.timestamp.isoformat()} {self.actor_username} "
            f"{self.action} {self.target_type}:{self.target_id}"
        )
