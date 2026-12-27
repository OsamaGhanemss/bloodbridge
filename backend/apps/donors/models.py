"""Donor model with encrypted deferred_until field (ADR-5, NFR-05)."""

from decimal import Decimal

from django.db import models
from django.db.models import CheckConstraint, Q

from apps.core.compatibility import BLOOD_GROUP_CHOICES
from apps.core.encryption import EncryptedDateField


class Donor(models.Model):
    reference = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=200)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    birth_date = models.DateField()
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1)
    last_donation = models.DateField(null=True, blank=True)
    deferred_until = EncryptedDateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "bb_donor"
        ordering = ["reference"]
        constraints = [
            CheckConstraint(condition=Q(weight_kg__gt=Decimal("0")), name="donor_weight_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.reference} ({self.blood_group})"
