"""Donation recording and unit discard services (FR-03, FR-13, FR-17, FR-18)."""

from datetime import datetime, timedelta, timezone

from django.db import transaction
from django.shortcuts import get_object_or_404

from apps.audit.services import record_audit
from apps.core.exceptions import RuleViolationError
from apps.donations.models import (
    STATE_AVAILABLE,
    STATE_COLLECTED,
    STATE_DISCARDED,
    STATE_RESERVED,
    Unit,
)
from apps.donors.models import Donor
from bloodbridge import rules
from bloodbridge.clock import get_now


def record_donation(actor, donor_id: int, collected_at: datetime | None = None) -> Unit:
    """Record a donation enforcing deferral (FR-18) and 56-day gap (FR-03)."""
    if collected_at is None:
        collected_at = get_now()
    elif collected_at.tzinfo is None:
        collected_at = collected_at.replace(tzinfo=timezone.utc)
    else:
        collected_at = collected_at.astimezone(timezone.utc)

    # A future date would sidestep the 56-day and deferral rules below.
    if collected_at > get_now():
        raise RuleViolationError(
            "The collection time cannot be in the future.", code="collected_in_future"
        )

    collected_date = collected_at.date()

    with transaction.atomic():
        donor = get_object_or_404(Donor.objects.select_for_update(), id=donor_id)

        # FR-18: Deferred donor cannot donate until deferred_until (inclusive)
        if donor.deferred_until is not None and collected_date < donor.deferred_until:
            raise RuleViolationError(
                f"Donor is deferred until {donor.deferred_until.isoformat()} "
                f"and cannot donate yet.",
                code="donor_deferred",
            )

        # FR-03: At least 56 days since last donation
        if donor.last_donation is not None:
            gap_days = (collected_date - donor.last_donation).days
            if gap_days < rules.DONATION_INTERVAL_DAYS:
                raise RuleViolationError(
                    f"At least {rules.DONATION_INTERVAL_DAYS} days must pass since "
                    f"the last donation (got {gap_days} days).",
                    code="donation_interval_violation",
                )

        expires_at = collected_at + timedelta(days=rules.UNIT_EXPIRY_DAYS)
        unit = Unit.objects.create(
            donor=donor,
            blood_group=donor.blood_group,
            collected_at=collected_at,
            expires_at=expires_at,
            state=STATE_COLLECTED,
        )
        donor.last_donation = collected_date
        donor.save(update_fields=["last_donation"])

        record_audit(
            actor,
            action="donation",
            target_type="unit",
            target_id=unit.id,
            details={"unit_id": unit.id, "donor_id": donor.id, "blood_group": unit.blood_group},
        )
    return unit


def discard_unit(actor, unit_id: int, reason: str) -> dict:
    """Discard a damaged unit (FR-13 for Available; FR-17 with replacement for Reserved)."""
    reason = (reason or "").strip()
    if not reason:
        raise RuleViolationError("A discard reason is mandatory.", code="missing_reason")

    with transaction.atomic():
        unit = get_object_or_404(Unit.objects.select_for_update(), id=unit_id)

        if unit.state == STATE_AVAILABLE:
            unit.state = STATE_DISCARDED
            unit.discard_reason = reason
            unit.save(update_fields=["state", "discard_reason"])
            record_audit(
                actor,
                action="discard",
                target_type="unit",
                target_id=unit.id,
                details={"unit_id": unit.id, "reason": reason, "previous_state": STATE_AVAILABLE},
            )
            return {
                "unit_id": unit.id,
                "state": unit.state,
                "discard_reason": unit.discard_reason,
                "replacement_unit_id": None,
                "shortage": False,
            }

        if unit.state == STATE_RESERVED:
            from apps.allocation.services import handle_damaged_reserved_unit

            return handle_damaged_reserved_unit(actor, unit, reason)

        raise RuleViolationError(
            f"Only Available or Reserved units can be discarded as damaged "
            f"(current state: {unit.state}).",
            code="invalid_unit_state",
        )
