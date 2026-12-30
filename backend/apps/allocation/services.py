"""Safety-critical allocation, issue, and replacement services (FR-06, FR-07, FR-17, FR-19)."""

import random
import time
from datetime import timedelta

from django.db import IntegrityError, OperationalError, transaction
from django.shortcuts import get_object_or_404

from apps.allocation.models import (
    RES_STATUS_ACTIVE,
    RES_STATUS_ISSUED,
    RES_STATUS_REPLACED,
    Reservation,
)
from apps.audit.services import record_audit
from apps.core.compatibility import compatible_donor_groups_for, recipient_count
from apps.core.exceptions import ConflictError, RuleViolationError
from apps.donations.models import (
    STATE_AVAILABLE,
    STATE_DISCARDED,
    STATE_ISSUED,
    STATE_RESERVED,
    Unit,
)
from apps.notifications.services import notify_user
from apps.requests.models import (
    REQ_STATE_CANCELLED,
    REQ_STATE_FULFILLED,
    REQ_STATE_OPEN,
    REQ_STATE_PARTIALLY_RESERVED,
    REQ_STATE_RESERVED,
    BloodRequest,
)
from bloodbridge import rules
from bloodbridge.clock import get_now


def _select_and_reserve_units(actor, req: BloodRequest, needed: int, now) -> list[Reservation]:
    """Select compatible Available units obeying FR-06 order and reserve them inside caller's tx."""
    if needed <= 0:
        return []

    compatible_groups = compatible_donor_groups_for(req.blood_group)
    cutoff = now + timedelta(hours=rules.RESERVATION_EXCLUSION_HOURS)

    # Strict `>` excludes units expiring within or at exactly 24 hours (FR-06, T-03)
    candidates_qs = (
        Unit.objects.select_for_update()
        .filter(
            state=STATE_AVAILABLE,
            blood_group__in=compatible_groups,
            expires_at__gt=cutoff,
        )
        .only("id", "blood_group", "expires_at", "state")
        .order_by("expires_at", "id")
    )
    candidates = list(candidates_qs)

    # Sort: (0) exact match first, (1) fewest compatible recipient groups first, (2) earliest expiry
    candidates.sort(
        key=lambda u: (
            0 if u.blood_group == req.blood_group else 1,
            recipient_count(u.blood_group),
            u.expires_at,
            u.id,
        )
    )

    reserved_until = now + timedelta(hours=rules.RESERVATION_HOURS)
    created: list[Reservation] = []

    for unit in candidates[:needed]:
        res = Reservation.objects.create(
            request=req,
            unit=unit,
            reserved_at=now,
            reserved_until=reserved_until,
            status=RES_STATUS_ACTIVE,
        )
        unit.state = STATE_RESERVED
        unit.save(update_fields=["state"])

        record_audit(
            actor,
            action="reserve",
            target_type="unit",
            target_id=unit.id,
            details={
                "unit_id": unit.id,
                "request_id": req.id,
                "reservation_id": res.id,
                "reserved_until": reserved_until.isoformat(),
                "unit_blood_group": unit.blood_group,
                "request_blood_group": req.blood_group,
            },
        )
        created.append(res)

    return created


def _recompute_request_state(req: BloodRequest) -> tuple[int, int]:
    """Update request state from its active/issued reservation counts. Returns (total, issued)."""
    active_count = req.reservations.filter(status=RES_STATUS_ACTIVE).count()
    issued_count = req.reservations.filter(status=RES_STATUS_ISSUED).count()
    total = active_count + issued_count

    if issued_count >= req.units_needed:
        req.state = REQ_STATE_FULFILLED
    elif total >= req.units_needed:
        req.state = REQ_STATE_RESERVED
    elif total > 0:
        req.state = REQ_STATE_PARTIALLY_RESERVED
    else:
        req.state = REQ_STATE_OPEN
    req.save(update_fields=["state"])
    return total, issued_count


def allocate_request(actor, request_id: int, max_retries: int = 15) -> dict:
    """Allocate compatible units to a request in one transaction with row lock + unique index."""
    last_error: Exception | None = None
    for attempt in range(max_retries):
        now = get_now()
        try:
            with transaction.atomic():
                req = get_object_or_404(BloodRequest.objects.select_for_update(), id=request_id)
                if req.state in (REQ_STATE_CANCELLED, REQ_STATE_FULFILLED, REQ_STATE_RESERVED):
                    raise RuleViolationError(
                        f"Request R-{req.id:04d} cannot be allocated in state '{req.state}'.",
                        code="invalid_request_state",
                    )

                existing_count = req.reservations.filter(
                    status__in=[RES_STATUS_ACTIVE, RES_STATUS_ISSUED]
                ).count()
                needed = req.units_needed - existing_count

                created = _select_and_reserve_units(actor, req, needed, now)
                total, _ = _recompute_request_state(req)
                shortage = max(0, req.units_needed - total)

                if created:
                    msg = f"Reserved {len(created)} unit(s) for request R-{req.id:04d}."
                    if shortage > 0:
                        msg += f" Shortage: {shortage} unit(s) still needed."
                    notify_user(req.requested_by, kind="reservation_created", message=msg)

                return {
                    "request_id": req.id,
                    "request_state": req.state,
                    "reserved_now": len(created),
                    "total_allocated": total,
                    "shortage": shortage,
                    "reservations": created,
                }
        except IntegrityError as exc:
            # Partial unique index caught a concurrent double-reservation: roll back and retry
            last_error = exc
            if attempt + 1 < max_retries:
                continue
        except OperationalError as exc:
            # Transient SQLite write-lock contention, or PostgreSQL resolving a lock cycle
            text = str(exc).lower()
            if ("locked" in text or "deadlock" in text) and attempt + 1 < max_retries:
                last_error = exc
                time.sleep(0.015 * min(attempt + 1, 6) + random.uniform(0.005, 0.03))
                continue
            raise

    raise ConflictError(
        "Concurrent allocation conflict occurred. Please retry.",
        code="allocation_conflict",
    ) from last_error


def issue_reservation(actor, reservation_id: int, crossmatch_done: bool) -> dict:
    """Issue a Reserved unit only after explicit crossmatch confirmation (FR-07, FR-19)."""
    if crossmatch_done is not True:
        raise RuleViolationError(
            "Crossmatch confirmation is required before issuing a unit. "
            "The crossmatch is performed outside BloodBridge.",
            code="crossmatch_required",
        )

    now = get_now()
    with transaction.atomic():
        res = get_object_or_404(Reservation.objects.select_for_update(), id=reservation_id)
        unit = Unit.objects.select_for_update().get(id=res.unit_id)
        req = BloodRequest.objects.select_for_update().get(id=res.request_id)

        if res.status != RES_STATUS_ACTIVE or unit.state != STATE_RESERVED:
            raise RuleViolationError(
                f"Only an active Reserved unit can be issued "
                f"(reservation={res.status}, unit={unit.state}).",
                code="invalid_reservation_state",
            )

        # The lapse job runs every 5 minutes; never issue in the gap before it has run. The unit
        # itself may already be past its 42-day expiry by then.
        if res.reserved_until <= now or unit.expires_at <= now:
            raise RuleViolationError(
                f"The {rules.RESERVATION_HOURS}-hour reservation has ended; "
                f"allocate the request again.",
                code="reservation_overdue",
            )

        res.status = RES_STATUS_ISSUED
        res.crossmatch_confirmed = True
        res.issued_by = actor
        res.issued_at = now
        res.save(update_fields=["status", "crossmatch_confirmed", "issued_by", "issued_at"])

        unit.state = STATE_ISSUED
        unit.save(update_fields=["state"])

        _, issued_count = _recompute_request_state(req)

        record_audit(
            actor,
            action="issue",
            target_type="unit",
            target_id=unit.id,
            details={
                "unit_id": unit.id,
                "reservation_id": res.id,
                "request_id": req.id,
                "crossmatch_confirmed": True,
                "officer": actor.username,
            },
        )

        if req.state == REQ_STATE_FULFILLED:
            notify_user(
                req.requested_by,
                kind="request_fulfilled",
                message=(
                    f"Request R-{req.id:04d} is Fulfilled: all {issued_count} unit(s) "
                    f"have been issued after crossmatch confirmation."
                ),
            )

        return {
            "reservation_id": res.id,
            "unit_id": unit.id,
            "unit_state": unit.state,
            "request_id": req.id,
            "request_state": req.state,
            "crossmatch_confirmed": res.crossmatch_confirmed,
            "issued_at": res.issued_at.isoformat(),
        }


def handle_damaged_reserved_unit(actor, unit: Unit, reason: str) -> dict:
    """FR-17: discard a damaged Reserved unit, close its reservation, and try to replace it."""
    now = get_now()
    active_res = (
        Reservation.objects.select_for_update()
        .filter(unit=unit, status=RES_STATUS_ACTIVE)
        .first()
    )

    unit.state = STATE_DISCARDED
    unit.discard_reason = reason
    unit.save(update_fields=["state", "discard_reason"])

    record_audit(
        actor,
        action="discard",
        target_type="unit",
        target_id=unit.id,
        details={"unit_id": unit.id, "reason": reason, "previous_state": STATE_RESERVED},
    )

    replacement_unit_id = None
    shortage = False

    if active_res is not None:
        active_res.status = RES_STATUS_REPLACED
        active_res.save(update_fields=["status"])

        req = BloodRequest.objects.select_for_update().get(id=active_res.request_id)
        replacements = _select_and_reserve_units(actor, req, 1, now)
        total, _ = _recompute_request_state(req)
        shortage = total < req.units_needed

        if replacements:
            replacement_unit_id = replacements[0].unit_id
            msg = (
                f"Reserved unit U-{unit.id:06d} for request R-{req.id:04d} was damaged and "
                f"discarded. Replacement unit U-{replacement_unit_id:06d} has been reserved."
            )
        else:
            msg = (
                f"Reserved unit U-{unit.id:06d} for request R-{req.id:04d} was damaged and "
                f"discarded. No compatible replacement is currently available (shortage)."
            )
        notify_user(req.requested_by, kind="unit_replaced", message=msg)

    return {
        "unit_id": unit.id,
        "state": unit.state,
        "discard_reason": unit.discard_reason,
        "replacement_unit_id": replacement_unit_id,
        "shortage": shortage,
    }
