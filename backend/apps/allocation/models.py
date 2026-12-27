"""Reservation model with partial unique index preventing double reservation (ADR-2, T-04)."""

from django.db import models
from django.db.models import Q, UniqueConstraint

from apps.accounts.models import User
from apps.donations.models import Unit
from apps.requests.models import BloodRequest

RES_STATUS_ACTIVE = "ACTIVE"
RES_STATUS_ISSUED = "ISSUED"
RES_STATUS_LAPSED = "LAPSED"
RES_STATUS_CANCELLED = "CANCELLED"
RES_STATUS_REPLACED = "REPLACED"

RESERVATION_STATUS_CHOICES = [
    (RES_STATUS_ACTIVE, RES_STATUS_ACTIVE),
    (RES_STATUS_ISSUED, RES_STATUS_ISSUED),
    (RES_STATUS_LAPSED, RES_STATUS_LAPSED),
    (RES_STATUS_CANCELLED, RES_STATUS_CANCELLED),
    (RES_STATUS_REPLACED, RES_STATUS_REPLACED),
]


class Reservation(models.Model):
    request = models.ForeignKey(BloodRequest, on_delete=models.CASCADE, related_name="reservations")
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name="reservations")
    reserved_at = models.DateTimeField()
    reserved_until = models.DateTimeField(db_index=True)
    status = models.CharField(
        max_length=16, choices=RESERVATION_STATUS_CHOICES, default=RES_STATUS_ACTIVE
    )
    crossmatch_confirmed = models.BooleanField(default=False)
    issued_by = models.ForeignKey(
        User, on_delete=models.PROTECT, null=True, blank=True, related_name="issued_reservations"
    )
    issued_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "bb_reservation"
        ordering = ["reserved_at", "id"]
        constraints = [
            # Safety net (ADR-2): at most one ACTIVE reservation per unit at the database level
            UniqueConstraint(
                fields=["unit"],
                condition=Q(status=RES_STATUS_ACTIVE),
                name="unique_active_reservation_per_unit",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Res-{self.id} unit=U-{self.unit_id:06d} "
            f"req=R-{self.request_id:04d} ({self.status})"
        )
