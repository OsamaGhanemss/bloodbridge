"""T-05 Donor eligibility, T-06 Donation interval/deferral, T-07 Screening rules."""

from datetime import date, timedelta

import pytest

from apps.accounts.models import ROLE_BANK_OFFICER
from apps.core.exceptions import RuleViolationError
from apps.donations.models import STATE_AVAILABLE, STATE_COLLECTED, STATE_DISCARDED
from apps.donations.services import record_donation
from apps.donors.services import register_donor
from apps.notifications.models import Notification
from apps.screening.services import record_screening
from tests.conftest import BASE_NOW


def _birth_for_age(age: int) -> date:
    today = BASE_NOW.date()
    return date(today.year - age, today.month, today.day)


@pytest.mark.django_db
def test_t05_donor_eligibility_boundaries(tech_user):
    # Age boundaries: 17 reject, 18 accept, 65 accept, 66 reject
    with pytest.raises(RuleViolationError):
        register_donor(tech_user, "D-AGE17", "Young", "O+", _birth_for_age(17), "60")
    d18 = register_donor(tech_user, "D-AGE18", "Age 18", "O+", _birth_for_age(18), "60")
    assert d18.id is not None
    d65 = register_donor(tech_user, "D-AGE65", "Age 65", "O+", _birth_for_age(65), "60")
    assert d65.id is not None
    with pytest.raises(RuleViolationError):
        register_donor(tech_user, "D-AGE66", "Old", "O+", _birth_for_age(66), "60")

    # Weight boundaries: 49 reject, 50 accept
    with pytest.raises(RuleViolationError):
        register_donor(tech_user, "D-W49", "Light", "A+", _birth_for_age(25), "49")
    d50 = register_donor(tech_user, "D-W50", "Min Weight", "A+", _birth_for_age(25), "50")
    assert d50.weight_kg == 50

    # Duplicate reference rejected
    with pytest.raises(RuleViolationError):
        register_donor(tech_user, "D-W50", "Dup", "A+", _birth_for_age(25), "65")

    # Invalid blood group rejected
    with pytest.raises(RuleViolationError):
        register_donor(tech_user, "D-BADBG", "Bad Group", "C+", _birth_for_age(25), "65")


@pytest.mark.django_db
def test_t06_donation_interval_and_fr18_deferral(tech_user, make_donor):
    donor = make_donor(blood_group="O-", last_donation=BASE_NOW.date() - timedelta(days=55))
    with pytest.raises(RuleViolationError):
        record_donation(tech_user, donor.id, BASE_NOW)

    donor_ok = make_donor(blood_group="O-", last_donation=BASE_NOW.date() - timedelta(days=56))
    unit = record_donation(tech_user, donor_ok.id, BASE_NOW)
    assert unit.state == STATE_COLLECTED
    assert unit.expires_at == BASE_NOW + timedelta(days=42)

    # FR-18 deferral boundary: rejected day before, accepted on end date
    deferred_day_after = make_donor(
        blood_group="A+",
        last_donation=BASE_NOW.date() - timedelta(days=100),
        deferred_until=BASE_NOW.date() + timedelta(days=1),
    )
    with pytest.raises(RuleViolationError):
        record_donation(tech_user, deferred_day_after.id, BASE_NOW)

    deferred_ends_today = make_donor(
        blood_group="A+",
        last_donation=BASE_NOW.date() - timedelta(days=100),
        deferred_until=BASE_NOW.date(),
    )
    unit2 = record_donation(tech_user, deferred_ends_today.id, BASE_NOW)
    assert unit2.state == STATE_COLLECTED


@pytest.mark.django_db
@pytest.mark.parametrize("reactive_marker", ["hiv", "hbv", "hcv", "syphilis"])
def test_t07_screening_reactive_discards_and_defers_12_months(
    tech_user, make_donor, reactive_marker
):
    donor = make_donor(blood_group="B+")
    unit = record_donation(tech_user, donor.id, BASE_NOW)
    payload = {"hiv": "negative", "hbv": "negative", "hcv": "negative", "syphilis": "negative"}
    payload[reactive_marker] = "reactive"

    _, updated_unit, outcome = record_screening(
        tech_user, unit.id, confirmed_group="B+", **payload
    )
    assert outcome == "discarded_deferred"
    assert updated_unit.state == STATE_DISCARDED
    donor.refresh_from_db()
    assert donor.deferred_until == date(BASE_NOW.year + 1, BASE_NOW.month, BASE_NOW.day)


@pytest.mark.django_db
def test_t07_screening_negative_match_and_group_mismatch(tech_user, officer_user, make_donor):
    assert officer_user.role == ROLE_BANK_OFFICER

    # Happy path: all negative + confirmed group matches -> Available
    d1 = make_donor(blood_group="AB-")
    u1 = record_donation(tech_user, d1.id, BASE_NOW)
    _, u1_after, outcome1 = record_screening(
        tech_user, u1.id, "negative", "negative", "negative", "negative", "AB-"
    )
    assert outcome1 == "available"
    assert u1_after.state == STATE_AVAILABLE

    # Group mismatch -> stays Collected and creates discrepancy alert for bank officer
    d2 = make_donor(blood_group="O+")
    u2 = record_donation(tech_user, d2.id, BASE_NOW)
    _, u2_after, outcome2 = record_screening(
        tech_user, u2.id, "negative", "negative", "negative", "negative", "A+"
    )
    assert outcome2 == "group_mismatch"
    assert u2_after.state == STATE_COLLECTED
    assert Notification.objects.filter(user=officer_user, kind="group_discrepancy").exists()
