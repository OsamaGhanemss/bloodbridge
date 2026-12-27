"""Shared pytest fixtures for BloodBridge test suite."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.authentication import issue_mock_token
from apps.accounts.models import (
    ROLE_ADMIN,
    ROLE_BANK_OFFICER,
    ROLE_HOSPITAL_STAFF,
    ROLE_LAB_TECHNICIAN,
    User,
)
from apps.donations.models import STATE_AVAILABLE, Unit
from apps.donors.models import Donor
from bloodbridge.clock import reset_clock, set_clock

BASE_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _reset_test_clock():
    set_clock(BASE_NOW)
    yield
    reset_clock()


@pytest.fixture
def tech_user(db) -> User:
    return User.objects.create(
        oidc_sub="sub-tech1",
        username="tech1",
        name="Lab Tech",
        email="tech1@test.local",
        role=ROLE_LAB_TECHNICIAN,
    )


@pytest.fixture
def officer_user(db) -> User:
    return User.objects.create(
        oidc_sub="sub-off1",
        username="off1",
        name="Bank Officer",
        email="off1@test.local",
        role=ROLE_BANK_OFFICER,
    )


@pytest.fixture
def staff_user(db) -> User:
    return User.objects.create(
        oidc_sub="sub-staff1",
        username="staff1",
        name="Ward Staff 1",
        email="staff1@test.local",
        role=ROLE_HOSPITAL_STAFF,
        ward="Ward A",
    )


@pytest.fixture
def other_staff_user(db) -> User:
    return User.objects.create(
        oidc_sub="sub-staff2",
        username="staff2",
        name="Ward Staff 2",
        email="staff2@test.local",
        role=ROLE_HOSPITAL_STAFF,
        ward="Ward B",
    )


@pytest.fixture
def admin_user(db) -> User:
    return User.objects.create(
        oidc_sub="sub-admin1",
        username="admin1",
        name="System Admin",
        email="admin1@test.local",
        role=ROLE_ADMIN,
    )


def auth_client(user: User | None) -> APIClient:
    client = APIClient()
    if user is not None:
        token = issue_mock_token(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def make_donor(db):
    counter = {"n": 0}

    def _create(
        blood_group: str = "O+",
        age_years: int = 30,
        weight_kg: str = "70.0",
        reference: str | None = None,
        last_donation: date | None = None,
        deferred_until: date | None = None,
    ) -> Donor:
        counter["n"] += 1
        ref = reference or f"D-TEST-{counter['n']:04d}"
        today = BASE_NOW.date()
        return Donor.objects.create(
            reference=ref,
            name=f"Donor {ref}",
            blood_group=blood_group,
            birth_date=date(today.year - age_years, today.month, today.day),
            weight_kg=Decimal(weight_kg),
            last_donation=last_donation,
            deferred_until=deferred_until,
        )

    return _create


@pytest.fixture
def make_unit(db, make_donor):
    def _create(
        blood_group: str = "O+",
        state: str = STATE_AVAILABLE,
        expires_in_hours: float = 24 * 20,
        donor: Donor | None = None,
    ) -> Unit:
        d = donor or make_donor(blood_group=blood_group)
        expires_at = BASE_NOW + timedelta(hours=expires_in_hours)
        collected_at = expires_at - timedelta(days=42)
        return Unit.objects.create(
            donor=d,
            blood_group=blood_group,
            collected_at=collected_at,
            expires_at=expires_at,
            state=state,
        )

    return _create
