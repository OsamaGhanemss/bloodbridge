"""ScreeningResult model with field-level Fernet encryption at rest (ADR-5, NFR-05)."""

from django.db import models

from apps.accounts.models import User
from apps.core.encryption import EncryptedCharField
from apps.donations.models import Unit

VALID_SCREENING_VALUES = ("negative", "reactive")


class ScreeningResult(models.Model):
    unit = models.OneToOneField(Unit, on_delete=models.CASCADE, related_name="screening_result")
    hiv = EncryptedCharField()
    hbv = EncryptedCharField()
    hcv = EncryptedCharField()
    syphilis = EncryptedCharField()
    confirmed_group = EncryptedCharField()
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField()

    class Meta:
        db_table = "bb_screening_result"

    def __str__(self) -> str:
        return f"Screening for unit U-{self.unit_id:06d}"
