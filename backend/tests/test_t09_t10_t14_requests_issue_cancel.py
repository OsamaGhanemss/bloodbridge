"""T-09 Ward requests, T-10 Crossmatch-confirmed issue, T-14 Request cancellation."""

import pytest

from apps.allocation.services import allocate_request, issue_reservation
from apps.audit.models import AuditEntry
from apps.core.exceptions import ForbiddenError, RuleViolationError
from apps.donations.models import STATE_AVAILABLE, STATE_ISSUED
from apps.notifications.models import Notification
from apps.requests.services import cancel_request, create_request


@pytest.mark.django_db
def test_t09_request_boundaries_and_emergency_alert(staff_user, officer_user):
    with pytest.raises(RuleViolationError):
        create_request(staff_user, "Ward A", "P-9001", "O+", 0, "routine")
    with pytest.raises(RuleViolationError):
        create_request(staff_user, "Ward A", "P-9001", "O+", 7, "routine")

    r1 = create_request(staff_user, "Ward A", "P-9001", "O+", 1, "routine")
    r6 = create_request(staff_user, "Ward A", "P-9002", "O+", 6, "emergency")
    assert r1.units_needed == 1
    assert r6.units_needed == 6
    assert Notification.objects.filter(user=officer_user, kind="emergency_request").count() == 1


@pytest.mark.django_db
def test_t10_issue_requires_crossmatch_and_fulfills_request(
    staff_user, officer_user, make_unit
):
    make_unit(blood_group="A+", expires_in_hours=24 * 10)
    u2 = make_unit(blood_group="A+", expires_in_hours=24 * 11)
    req = create_request(staff_user, "Ward A", "P-9010", "A+", 2, "routine")
    alloc = allocate_request(officer_user, req.id)
    res1, res2 = alloc["reservations"]

    # Missing crossmatch confirmation rejected
    with pytest.raises(RuleViolationError):
        issue_reservation(officer_user, res1.id, crossmatch_done=False)

    # First unit issued -> request still Reserved
    out1 = issue_reservation(officer_user, res1.id, crossmatch_done=True)
    assert out1["unit_state"] == STATE_ISSUED
    assert out1["request_state"] == "Reserved"

    # Second unit issued -> request Fulfilled + notification + audit with officer & flag
    out2 = issue_reservation(officer_user, res2.id, crossmatch_done=True)
    assert out2["request_state"] == "Fulfilled"
    assert Notification.objects.filter(user=staff_user, kind="request_fulfilled").exists()

    issue_audits = AuditEntry.objects.filter(action="issue", target_id=str(u2.id))
    assert issue_audits.exists()
    assert issue_audits.first().details["crossmatch_confirmed"] is True
    assert issue_audits.first().details["officer"] == officer_user.username


@pytest.mark.django_db
def test_t14_cancel_releases_live_reservations_and_enforces_ownership(
    staff_user, other_staff_user, officer_user, make_unit
):
    u1 = make_unit(blood_group="B-", expires_in_hours=24 * 10)
    u2 = make_unit(blood_group="B-", expires_in_hours=24 * 11)
    req = create_request(staff_user, "Ward A", "P-9014", "B-", 2, "routine")
    alloc = allocate_request(officer_user, req.id)
    res1, res2 = alloc["reservations"]

    # Issue u1, leave u2 Reserved
    issue_reservation(officer_user, res1.id, crossmatch_done=True)

    # Unrelated staff user gets Forbidden
    with pytest.raises(ForbiddenError):
        cancel_request(other_staff_user, req.id)

    # Requester cancels -> u2 returns to Available, u1 stays Issued
    cancelled_req, released = cancel_request(staff_user, req.id)
    assert cancelled_req.state == "Cancelled"
    assert released == 1

    u1.refresh_from_db()
    u2.refresh_from_db()
    assert u1.state == STATE_ISSUED
    assert u2.state == STATE_AVAILABLE
