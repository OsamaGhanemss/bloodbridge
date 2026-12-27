"""T-11 Lapse job, T-12 Expiry job, T-15 Donor reminder log, T-25 Accelerated simulated day."""

from datetime import timedelta

import pytest

from apps.allocation.models import RES_STATUS_ACTIVE, RES_STATUS_LAPSED
from apps.allocation.services import allocate_request
from apps.donations.models import STATE_AVAILABLE, STATE_EXPIRED, STATE_RESERVED
from apps.jobs.models import JobHeartbeat
from apps.jobs.services import HEARTBEAT_JOB_NAME, run_donor_reminders_job, run_lapse_and_expiry_job
from apps.notifications.models import Notification
from apps.requests.services import create_request
from bloodbridge.clock import set_clock
from tests.conftest import BASE_NOW


@pytest.mark.django_db
def test_t11_lapse_job_with_controllable_clock(staff_user, officer_user, make_unit):
    unit = make_unit(blood_group="O-", expires_in_hours=24 * 10)
    req = create_request(staff_user, "Ward A", "P-1101", "O-", 1, "routine")
    alloc = allocate_request(officer_user, req.id)
    res = alloc["reservations"][0]

    # At 23h 59m: still live
    set_clock(BASE_NOW + timedelta(hours=23, minutes=59))
    summary_before = run_lapse_and_expiry_job()
    assert summary_before["lapsed"] == 0
    res.refresh_from_db()
    assert res.status == RES_STATUS_ACTIVE

    # At 24h: lapsed and returned to Available + requester notified + heartbeat written
    set_clock(BASE_NOW + timedelta(hours=24))
    summary_after = run_lapse_and_expiry_job()
    assert summary_after["lapsed"] == 1
    res.refresh_from_db()
    unit.refresh_from_db()
    assert res.status == RES_STATUS_LAPSED
    assert unit.state == STATE_AVAILABLE
    assert Notification.objects.filter(user=staff_user, kind="reservation_lapsed").exists()
    assert JobHeartbeat.objects.filter(job_name=HEARTBEAT_JOB_NAME).exists()


@pytest.mark.django_db
def test_t12_unit_expiry_day41_vs_day42(make_unit):
    unit = make_unit(blood_group="A-", expires_in_hours=24 * 42)
    # Day 41: still Available
    set_clock(BASE_NOW + timedelta(days=41))
    s41 = run_lapse_and_expiry_job()
    assert s41["expired"] == 0
    unit.refresh_from_db()
    assert unit.state == STATE_AVAILABLE

    # Day 42: Expired
    set_clock(BASE_NOW + timedelta(days=42))
    s42 = run_lapse_and_expiry_job()
    assert s42["expired"] == 1
    unit.refresh_from_db()
    assert unit.state == STATE_EXPIRED


@pytest.mark.django_db
def test_t15_donor_reminder_logged_once_per_eligibility_date(make_donor):
    d_ready = make_donor(last_donation=BASE_NOW.date() - timedelta(days=56))
    make_donor(last_donation=BASE_NOW.date() - timedelta(days=55))
    make_donor(
        last_donation=BASE_NOW.date() - timedelta(days=100),
        deferred_until=BASE_NOW.date() + timedelta(days=10),
    )

    first = run_donor_reminders_job()
    assert first["reminders_logged"] == 1
    assert Notification.objects.filter(donor_id=d_ready.id, kind="donor_reminder").count() == 1

    # Running again must NOT create duplicate reminder
    second = run_donor_reminders_job()
    assert second["reminders_logged"] == 0


@pytest.mark.django_db
def test_t25_simulated_day_releases_lapsed_within_5_minutes(staff_user, officer_user, make_unit):
    unit = make_unit(blood_group="AB+", expires_in_hours=24 * 15)
    req = create_request(staff_user, "Ward A", "P-2501", "AB+", 1, "routine")
    allocate_request(officer_user, req.id)

    # Simulate cron ticks every 5 minutes across 24 hours + 5 minutes
    released_at = None
    for minutes in range(5, 24 * 60 + 10, 5):
        tick = BASE_NOW + timedelta(minutes=minutes)
        set_clock(tick)
        res = run_lapse_and_expiry_job()
        if res["lapsed"] == 1:
            released_at = tick
            break

    assert released_at is not None
    assert (released_at - (BASE_NOW + timedelta(hours=24))) <= timedelta(minutes=5)
    unit.refresh_from_db()
    assert unit.state == STATE_AVAILABLE
    assert unit.state != STATE_RESERVED
