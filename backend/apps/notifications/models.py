"""Notification log model (in-app alerts and logged donor reminders; no external e-mail)."""

from django.db import models

from apps.accounts.models import User


class Notification(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications"
    )
    donor_id = models.IntegerField(null=True, blank=True, db_index=True)
    kind = models.CharField(max_length=64, db_index=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    dedup_key = models.CharField(max_length=160, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "bb_notification"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.kind}: {self.message[:40]}"
