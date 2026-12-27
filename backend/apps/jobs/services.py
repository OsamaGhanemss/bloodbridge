"""Scheduled lapse, expiry, and donor reminder log jobs (FR-08, FR-09, FR-12)."""

from datetime import date, timedelta

from django.db import transaction

from apps.allocation.models import RES_STATUS_ACTIVE, RES_STATUS_LAPSED, Reservation
from apps.allocation.services import _recompute_request_state
from apps.audit.services import record_audit
from apps.donations.models import STATE_AVAILABLE, STATE_EXPIRED, Unit
from apps.donors.models import Donor
from apps.jobs.models import JobHeartbeat
from apps.notifications.services import log_donor_reminder, notify_user
from apps.requests.models import REQ_STATE_CANCELLED, REQ_STATE_FULFILLED, BloodRequest
from bloodbridge import rules
from bloodbridge.clock import get_now

HEARTBEAT_JOB_NAME = "lapse_and_expiry"


def run_lapse_and_expiry_job() -> dict:
    """Lapse overdue 24h reservations (FR-08) and expire 42-day Available units (FR-09)."""
    now = get_now()
    lapsed_count = 0
    expired_count = 0

    with transaction.atomic():
        overdue_reservations = list(
            Reservation.objects.select_for_update()
            .select_related("unit", "request", "request__requested_by")
            .filter(status=RES_STATUS_ACTIVE, reserved_until__lte=now)
        )

        affected_request_ids: set[int] = set()
        for res in overdue_reservations:
            res.status = RES_STATUS_LAPSED
            res.save(update_fields=["status"])

            unit = Unit.objects.select_for_update().get(id=res.unit_id)
            unit.state = STATE_AVAILABLE if unit.expires_at > now else STATE_EXPIRED
            unit.save(update_fields=["state"])

            record_audit(
                None,
                action="lapse",
                target_type="unit",
                target_id=unit.id,
                details={
                    "unit_id": unit.id,
                    "reservation_id": res.id,
                    "request_id": res.request_id,
                    "new_unit_state": unit.state,
                },
            )
            notify_user(
                res.request.requested_by,
                kind="reservation_lapsed",
                message=(
                    f"Reservation for unit U-{unit.id:06d} on request R-{res.request_id:04d} "
                    f"lapsed after {rules.RESERVATION_HOURS} hours and returned to stock."
                ),
            )
            affected_request_ids.add(res.request_id)
            lapsed_count += 1

        for req_id in affected_request_ids:
            req = BloodRequest.objects.select_for_update().get(id=req_id)
            if req.state not in (REQ_STATE_CANCELLED, REQ_STATE_FULFILLED):
                _recompute_request_state(req)

        # FR-09: Expire Available units past 42 days (Reserved units are never expired here)
        expired_units = list(
            Unit.objects.select_for_update().filter(state=STATE_AVAILABLE, expires_at__lte=now)
        )
        for unit in expired_units:
            unit.state = STATE_EXPIRED
            unit.save(update_fields=["state"])
            record_audit(
                None,
                action="expire",
                target_type="unit",
                target_id=unit.id,
                details={"unit_id": unit.id, "expires_at": unit.expires_at.isoformat()},
            )
            expired_count += 1

        summary = {"lapsed": lapsed_count, "expired": expired_count}
        JobHeartbeat.objects.update_or_create(
            job_name=HEARTBEAT_JOB_NAME,
            defaults={"last_run_at": now, "status": "ok", "details": summary},
        )
    return summary


def run_donor_reminders_job() -> dict:
    """FR-12 (reduced scope): log one reminder per donor when 56 days pass since last donation."""
    today = get_now().date()
    reminders_created = 0

    donors = Donor.objects.filter(last_donation__isnull=False)
    for donor in donors:
        if donor.last_donation is None:
            continue
        # Compare encrypted deferred_until in Python (ADR-5)
        if donor.deferred_until is not None and today < donor.deferred_until:
            continue

        gap_days = (today - donor.last_donation).days
        if gap_days < rules.DONATION_INTERVAL_DAYS:
            continue

        gap_eligible_date = donor.last_donation + timedelta(days=rules.DONATION_INTERVAL_DAYS)
        eligibility_date = max(gap_eligible_date, donor.deferred_until or date.min)
        dedup_key = f"donor_reminder:{donor.id}:{eligibility_date.isoformat()}"
        msg = (
            f"Reminder logged for donor {donor.reference}: eligible to donate again "
            f"(since {eligibility_date.isoformat()}). No e-mail sent (MVP log-only mode)."
        )
        created = log_donor_reminder(donor_id=donor.id, message=msg, dedup_key=dedup_key)
        if created is not None:
            reminders_created += 1

    return {"reminders_logged": reminders_created}
