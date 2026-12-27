"""StockLevel model — seeded minimum stock per blood group (FR-10, FR-14 deferred UI)."""

from django.db import models

from apps.core.compatibility import BLOOD_GROUP_CHOICES


class StockLevel(models.Model):
    blood_group = models.CharField(max_length=3, primary_key=True, choices=BLOOD_GROUP_CHOICES)
    minimum = models.PositiveIntegerField(default=0)
    last_alert_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "bb_stock_level"

    def __str__(self) -> str:
        return f"{self.blood_group}: min={self.minimum}"
