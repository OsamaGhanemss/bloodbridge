"""JobHeartbeat model to detect stalled scheduled jobs (risk R-3, PMP 5.8)."""

from django.db import models


class JobHeartbeat(models.Model):
    job_name = models.CharField(max_length=64, primary_key=True)
    last_run_at = models.DateTimeField()
    status = models.CharField(max_length=16, default="ok")
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "bb_job_heartbeat"

    def __str__(self) -> str:
        return f"{self.job_name} @ {self.last_run_at.isoformat()} ({self.status})"
