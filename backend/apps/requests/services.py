"""Ward request creation and cancellation services (FR-05, FR-11)."""

from django.db import transaction
from django.shortcuts import get_object_or_404

from apps.accounts.models import ROLE_BANK_OFFICER
from apps.audit.services import record_audit
from apps.core.compatibility import BLOOD_GROUPS
from apps.core.exceptions import ForbiddenError, RuleViolationError
from apps.core.validation import REFERENCE_PATTERN, clean_text
from apps.donations.models import STATE_AVAILABLE, STATE_EXPIRED, Unit
from apps.notifications.services import notify_role
from apps.requests.models import (
    REQ_STATE_CANCELLED,
    REQ_STATE_FULFILLED,
    REQ_STATE_OPEN,
    URGENCY_EMERGENCY,
    URGENCY_ROUTINE,
    BloodRequest,
)
from bloodbridge import rules
from bloodbridge.clock import get_now


def create_request(
    actor,
    ward: str,
    patient_ref: str,
    blood_group: str,
    units_needed,
    urgency: str = URGENCY_ROUTINE,
) -> BloodRequest:
    """Create a ward request for 1–6 red-cell units (patient reference only, FR-05)."""
    ward = clean_text(ward or actor.ward, "Ward", 100)
    patient_ref = clean_text(patient_ref, "Patient reference", 64)
    blood_group = clean_text(blood_group, "Blood group", 16)
    urgency = clean_text(urgency or URGENCY_ROUTINE, "Urgency", 16).lower()

    if not patient_ref:
        raise RuleViolationError(
            "Patient reference number is required.", code="missing_patient_ref"
        )
    # NFR-05: a reference number only. Rejecting spaces and digit-free text stops typed names.
    if not REFERENCE_PATTERN.fullmatch(patient_ref):
        raise RuleViolationError(
            "Enter the patient reference number (for example P-77310), not a name.",
            code="invalid_patient_ref",
        )
    if not ward:
        raise RuleViolationError("Ward is required.", code="missing_ward")
    if blood_group not in BLOOD_GROUPS:
        raise RuleViolationError(
            f"Blood group '{blood_group}' is invalid.", code="invalid_blood_group"
        )
    if urgency not in (URGENCY_ROUTINE, URGENCY_EMERGENCY):
        raise RuleViolationError(
            "Urgency must be 'routine' or 'emergency'.", code="invalid_urgency"
        )

    try:
        units_int = int(units_needed)
    except (TypeError, ValueError) as exc:
        raise RuleViolationError(
            "units_needed must be an integer between 1 and 6.", code="invalid_units_needed"
        ) from exc

    if units_int < rules.MIN_REQUEST_UNITS or units_int > rules.MAX_REQUEST_UNITS:
        raise RuleViolationError(
            f"Request must ask for between {rules.MIN_REQUEST_UNITS} and {rules.MAX_REQUEST_UNITS} "
            f"units (got {units_int}).",
            code="invalid_units_needed",
        )

    now = get_now()
    with transaction.atomic():
        req = BloodRequest.objects.create(
            ward=ward,
            patient_ref=patient_ref,
            blood_group=blood_group,
            units_needed=units_int,
            urgency=urgency,
            state=REQ_STATE_OPEN,
            requested_by=actor,
            created_at=now,
        )
        if urgency == URGENCY_EMERGENCY:
            notify_role(
                ROLE_BANK_OFFICER,
                kind="emergency_request",
                message=(
                    f"EMERGENCY request R-{req.id:04d} from {req.ward}: "
                    f"{req.units_needed} x {req.blood_group} for patient ref {req.patient_ref}."
                ),
            )
        record_audit(
            actor,
            action="create_request",
            target_type="request",
            target_id=req.id,
            details={
                "request_id": req.id,
                "blood_group": req.blood_group,
                "units_needed": req.units_needed,
                "urgency": req.urgency,
            },
        )
    return req


def cancel_request(actor, request_id: int) -> tuple[BloodRequest, int]:
    """Cancel a request and release live reservations (FR-11). Issued units are unchanged."""
    from apps.allocation.models import RES_STATUS_ACTIVE, RES_STATUS_CANCELLED, Reservation

    now = get_now()
    with transaction.atomic():
        req = get_object_or_404(BloodRequest.objects.select_for_update(), id=request_id)

        if actor.role != ROLE_BANK_OFFICER and req.requested_by_id != actor.id:
            raise ForbiddenError(
                "Only the requesting staff member or a bank officer can cancel this request.",
                code="cancel_forbidden",
            )

        if req.state == REQ_STATE_CANCELLED:
            raise RuleViolationError("Request is already cancelled.", code="already_cancelled")
        if req.state == REQ_STATE_FULFILLED:
            raise RuleViolationError(
                "Fulfilled requests cannot be cancelled.", code="request_fulfilled"
            )

        active_reservations = list(
            Reservation.objects.select_for_update()
            .select_related("unit")
            .filter(request=req, status=RES_STATUS_ACTIVE)
        )

        released = 0
        for res in active_reservations:
            res.status = RES_STATUS_CANCELLED
            res.save(update_fields=["status"])

            unit = Unit.objects.select_for_update().get(id=res.unit_id)
            unit.state = STATE_AVAILABLE if unit.expires_at > now else STATE_EXPIRED
            unit.save(update_fields=["state"])
            released += 1

            record_audit(
                actor,
                action="cancel_reservation",
                target_type="unit",
                target_id=unit.id,
                details={
                    "unit_id": unit.id,
                    "request_id": req.id,
                    "reservation_id": res.id,
                    "new_unit_state": unit.state,
                },
            )

        req.state = REQ_STATE_CANCELLED
        req.save(update_fields=["state"])
        record_audit(
            actor,
            action="cancel_request",
            target_type="request",
            target_id=req.id,
            details={"request_id": req.id, "released_units": released},
        )
    return req, released
