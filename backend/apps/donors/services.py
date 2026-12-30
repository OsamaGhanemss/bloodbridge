"""Donor registration and eligibility rules (FR-02)."""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction

from apps.audit.services import record_audit
from apps.core.compatibility import BLOOD_GROUPS
from apps.core.exceptions import RuleViolationError
from apps.core.validation import REFERENCE_PATTERN, clean_text
from apps.donors.models import Donor
from bloodbridge import rules
from bloodbridge.clock import get_now

# Input sanity limit (typing errors), not a medical eligibility rule.
MAX_PLAUSIBLE_WEIGHT_KG = Decimal("400")


def calculate_age_years(birth_date: date, on_date: date) -> int:
    """Return exact completed years of age on ``on_date``."""
    years = on_date.year - birth_date.year
    if (on_date.month, on_date.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def register_donor(
    actor,
    reference: str,
    name: str,
    blood_group: str,
    birth_date: date,
    weight_kg,
) -> Donor:
    """Register a new donor enforcing age 18–65, weight >= 50 kg, valid group, unique reference."""
    reference = clean_text(reference, "Donor reference", 64)
    name = clean_text(name, "Donor name", 200)
    blood_group = clean_text(blood_group, "Blood group", 16)

    if not reference:
        raise RuleViolationError("Donor reference is required.", code="missing_reference")
    if not REFERENCE_PATTERN.fullmatch(reference):
        raise RuleViolationError(
            "Enter a donor reference number, for example D-002001.", code="invalid_reference"
        )
    if not name:
        raise RuleViolationError("Donor name is required.", code="missing_name")
    if blood_group not in BLOOD_GROUPS:
        raise RuleViolationError(
            f"Blood group '{blood_group}' is invalid. Must be one of {', '.join(BLOOD_GROUPS)}.",
            code="invalid_blood_group",
        )

    today = get_now().date()
    age = calculate_age_years(birth_date, today)
    if age < rules.MIN_DONOR_AGE or age > rules.MAX_DONOR_AGE:
        raise RuleViolationError(
            f"Donor age must be between {rules.MIN_DONOR_AGE} and {rules.MAX_DONOR_AGE} years "
            f"(got {age}).",
            code="invalid_age",
        )

    try:
        weight = Decimal(str(weight_kg))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise RuleViolationError("Weight must be a valid number.", code="invalid_weight") from exc

    if not weight.is_finite() or weight > MAX_PLAUSIBLE_WEIGHT_KG:
        raise RuleViolationError("Weight must be a valid number.", code="invalid_weight")

    if weight < Decimal(str(rules.MIN_DONOR_WEIGHT_KG)):
        raise RuleViolationError(
            f"Donor weight must be at least {rules.MIN_DONOR_WEIGHT_KG} kg (got {weight}).",
            code="invalid_weight",
        )

    if Donor.objects.filter(reference=reference).exists():
        raise RuleViolationError(
            f"Donor reference '{reference}' is already registered.",
            code="duplicate_reference",
        )

    with transaction.atomic():
        donor = Donor.objects.create(
            reference=reference,
            name=name,
            blood_group=blood_group,
            birth_date=birth_date,
            weight_kg=weight,
        )
        record_audit(
            actor,
            action="register_donor",
            target_type="donor",
            target_id=donor.id,
            details={"donor_id": donor.id, "reference": donor.reference},
        )
    return donor
