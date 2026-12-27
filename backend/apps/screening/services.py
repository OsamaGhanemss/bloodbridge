"""Screening rules service (FR-04, Figure 5.6)."""

import calendar
from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404

from apps.accounts.models import ROLE_BANK_OFFICER
from apps.audit.services import record_audit
from apps.core.compatibility import BLOOD_GROUPS
from apps.core.exceptions import RuleViolationError
from apps.donations.models import STATE_AVAILABLE, STATE_COLLECTED, STATE_DISCARDED, Unit
from apps.donors.models import Donor
from apps.notifications.services import notify_role
from apps.screening.models import VALID_SCREENING_VALUES, ScreeningResult
from bloodbridge import rules
from bloodbridge.clock import get_now


def add_months(source_date: date, months: int) -> date:
    """Add calendar months accurately, clamping end-of-month (e.g., Feb 29 -> Feb 28)."""
    month_index = source_date.month - 1 + months
    year = source_date.year + month_index // 12
    month = month_index % 12 + 1
    day = min(source_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def record_screening(
    actor,
    unit_id: int,
    hiv: str,
    hbv: str,
    hcv: str,
    syphilis: str,
    confirmed_group: str,
) -> tuple[ScreeningResult, Unit, str]:
    """Record 4 screening results and confirmed blood group in one transaction (FR-04)."""
    results_map = {
        "hiv": (hiv or "").strip().lower(),
        "hbv": (hbv or "").strip().lower(),
        "hcv": (hcv or "").strip().lower(),
        "syphilis": (syphilis or "").strip().lower(),
    }
    for test_name, value in results_map.items():
        if value not in VALID_SCREENING_VALUES:
            raise RuleViolationError(
                f"Screening test '{test_name}' must be 'negative' or 'reactive'.",
                code="invalid_screening_value",
            )

    confirmed_group = (confirmed_group or "").strip()
    if confirmed_group not in BLOOD_GROUPS:
        raise RuleViolationError(
            f"Confirmed blood group '{confirmed_group}' is invalid.",
            code="invalid_blood_group",
        )

    now = get_now()
    any_reactive = any(v == "reactive" for v in results_map.values())

    with transaction.atomic():
        unit = get_object_or_404(Unit.objects.select_for_update(), id=unit_id)
        if unit.state != STATE_COLLECTED:
            raise RuleViolationError(
                f"Screening can only be recorded for a Collected unit "
                f"(current state: {unit.state}).",
                code="invalid_unit_state",
            )

        if ScreeningResult.objects.filter(unit=unit).exists():
            raise RuleViolationError(
                "Screening results have already been recorded for this unit.",
                code="already_screened",
            )

        donor = Donor.objects.select_for_update().get(id=unit.donor_id)
        screening = ScreeningResult.objects.create(
            unit=unit,
            hiv=results_map["hiv"],
            hbv=results_map["hbv"],
            hcv=results_map["hcv"],
            syphilis=results_map["syphilis"],
            confirmed_group=confirmed_group,
            recorded_by=actor,
            recorded_at=now,
        )

        if any_reactive:
            unit.state = STATE_DISCARDED
            unit.discard_reason = "Reactive screening result"
            unit.save(update_fields=["state", "discard_reason"])

            donor.deferred_until = add_months(now.date(), rules.DEFERRAL_MONTHS)
            donor.save(update_fields=["deferred_until"])
            outcome = "discarded_deferred"
        elif confirmed_group != donor.blood_group:
            # Group mismatch: unit remains Collected and officers receive a discrepancy alert
            notify_role(
                ROLE_BANK_OFFICER,
                kind="group_discrepancy",
                message=(
                    f"Blood group discrepancy on unit U-{unit.id:06d}: "
                    f"donor group {donor.blood_group} vs confirmed group {confirmed_group}."
                ),
            )
            outcome = "group_mismatch"
        else:
            unit.state = STATE_AVAILABLE
            unit.save(update_fields=["state"])
            outcome = "available"

        # Audit records the action & outcome without exposing specific reactive test details
        record_audit(
            actor,
            action="screening",
            target_type="unit",
            target_id=unit.id,
            details={"unit_id": unit.id, "outcome": outcome, "unit_state": unit.state},
        )

    return screening, unit, outcome
