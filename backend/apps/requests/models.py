"""BloodRequest model — stores patient reference number only, NO patient name (NFR-05)."""

from django.db import models
from django.db.models import CheckConstraint, Q

from apps.accounts.models import User
from apps.core.compatibility import BLOOD_GROUP_CHOICES

URGENCY_ROUTINE = "routine"
URGENCY_EMERGENCY = "emergency"
URGENCY_CHOICES = [
    (URGENCY_ROUTINE, "Routine"),
    (URGENCY_EMERGENCY, "Emergency"),
]

REQ_STATE_OPEN = "Open"
REQ_STATE_PARTIALLY_RESERVED = "Partially reserved"
REQ_STATE_RESERVED = "Reserved"
REQ_STATE_FULFILLED = "Fulfilled"
REQ_STATE_CANCELLED = "Cancelled"

REQUEST_STATE_CHOICES = [
    (REQ_STATE_OPEN, REQ_STATE_OPEN),
    (REQ_STATE_PARTIALLY_RESERVED, REQ_STATE_PARTIALLY_RESERVED),
    (REQ_STATE_RESERVED, REQ_STATE_RESERVED),
    (REQ_STATE_FULFILLED, REQ_STATE_FULFILLED),
    (REQ_STATE_CANCELLED, REQ_STATE_CANCELLED),
]


class BloodRequest(models.Model):
    ward = models.CharField(max_length=100)
    patient_ref = models.CharField(max_length=64)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    units_needed = models.PositiveSmallIntegerField()
    urgency = models.CharField(max_length=16, choices=URGENCY_CHOICES, default=URGENCY_ROUTINE)
    state = models.CharField(max_length=24, choices=REQUEST_STATE_CHOICES, default=REQ_STATE_OPEN)
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="blood_requests")
    created_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "bb_request"
        ordering = ["-created_at", "-id"]
        constraints = [
            CheckConstraint(
                condition=Q(units_needed__gte=1) & Q(units_needed__lte=6),
                name="request_units_between_1_and_6",
            ),
        ]

    def __str__(self) -> str:
        return f"R-{self.id:04d} ({self.blood_group} x{self.units_needed}, {self.state})"
