"""Blood Unit model — the central state-machine object (PMP 5.1, Figure 5.1)."""

from django.db import models
from django.db.models import CheckConstraint, F, Q

from apps.core.compatibility import BLOOD_GROUP_CHOICES
from apps.donors.models import Donor

STATE_COLLECTED = "Collected"
STATE_AVAILABLE = "Available"
STATE_RESERVED = "Reserved"
STATE_ISSUED = "Issued"
STATE_DISCARDED = "Discarded"
STATE_EXPIRED = "Expired"

UNIT_STATE_CHOICES = [
    (STATE_COLLECTED, STATE_COLLECTED),
    (STATE_AVAILABLE, STATE_AVAILABLE),
    (STATE_RESERVED, STATE_RESERVED),
    (STATE_ISSUED, STATE_ISSUED),
    (STATE_DISCARDED, STATE_DISCARDED),
    (STATE_EXPIRED, STATE_EXPIRED),
]


class Unit(models.Model):
    donor = models.ForeignKey(Donor, on_delete=models.PROTECT, related_name="units")
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    collected_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    state = models.CharField(max_length=16, choices=UNIT_STATE_CHOICES, default=STATE_COLLECTED)
    discard_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "bb_unit"
        ordering = ["expires_at", "id"]
        indexes = [
            models.Index(fields=["state", "blood_group", "expires_at"]),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(expires_at__gt=F("collected_at")),
                name="unit_expires_after_collected",
            ),
        ]

    def __str__(self) -> str:
        return f"U-{self.id:06d} ({self.blood_group}, {self.state})"
