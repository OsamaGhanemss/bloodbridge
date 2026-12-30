"""Regression tests for the defects in docs/defect_log.md (found during release testing)."""

import time
from datetime import timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction

from apps.accounts import authentication
from apps.accounts.models import User
from apps.allocation.models import Reservation
from apps.allocation.services import allocate_request
from apps.audit.models import AuditEntry
from apps.donations.models import STATE_COLLECTED, STATE_RESERVED, Unit
from apps.jobs.services import run_lapse_and_expiry_job
from apps.requests.services import create_request
from bloodbridge.clock import set_clock
from tests.conftest import BASE_NOW, auth_client

ISSUER = "https://localhost/realms/bloodbridge"


@pytest.fixture
def oidc_token(settings, monkeypatch):
    """Switch the API to OIDC mode with a locally generated signing key."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    settings.AUTH_MODE = "oidc"
    settings.OIDC_ISSUER = ISSUER
    settings.OIDC_AUDIENCE = "bloodbridge-web"
    fake = SimpleNamespace(
        get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=key.public_key())
    )
    monkeypatch.setattr(authentication, "_get_jwk_client", lambda: fake)

    def _make(sub="kc-uuid-1", username="tech1", role="lab_technician", azp="bloodbridge-web"):
        now = int(time.time())
        return jwt.encode(
            {
                "sub": sub,
                "preferred_username": username,
                "name": username,
                "email": f"{username}@bloodbridge.local",
                "realm_access": {"roles": [role]},
                "azp": azp,
                "iss": ISSUER,
                "iat": now,
                "exp": now + 300,
            },
            key,
            algorithm="RS256",
        )

    return _make


def _me(token):
    client = auth_client(None)
    client.raise_request_exception = False
    return client.get("/api/me", HTTP_AUTHORIZATION=f"Bearer {token}")


# --- D-02: first Keycloak sign-in of a seeded user -------------------------------------------
@pytest.mark.django_db
def test_d02_oidc_sign_in_links_the_seeded_user(oidc_token):
    seeded = User.objects.create(
        oidc_sub="mock-sub-tech1", username="tech1", name="Lina Haddad",
        email="tech1@bloodbridge.local", role="lab_technician",
    )
    resp = _me(oidc_token())
    assert resp.status_code == 200
    assert resp.json()["id"] == seeded.id


@pytest.mark.django_db
def test_d02_container_restart_after_first_sign_in(oidc_token):
    """The API container seeds on every start; that must still work once a user is linked."""
    call_command("seed_data", donors=10, units=5, requests=5)
    assert _me(oidc_token()).status_code == 200
    call_command("seed_data", donors=10, units=5, requests=5)
    assert User.objects.count() == 4


@pytest.mark.django_db
def test_d02_oidc_never_takes_over_an_already_linked_user(oidc_token):
    User.objects.create(
        oidc_sub="kc-uuid-original", username="tech1", name="Lina",
        email="tech1@bloodbridge.local", role="lab_technician",
    )
    assert _me(oidc_token(sub="kc-uuid-attacker")).status_code == 401


# --- D-06: the role in the token wins over the stored role -----------------------------------
@pytest.mark.django_db
def test_d06_role_change_in_identity_provider_takes_effect(oidc_token):
    assert _me(oidc_token(role="bank_officer")).json()["role"] == "bank_officer"
    assert _me(oidc_token(role="hospital_staff")).json()["role"] == "hospital_staff"


# --- D-07: tokens issued to another client of the same realm ----------------------------------
@pytest.mark.django_db
def test_d07_token_for_another_client_is_rejected(oidc_token):
    assert _me(oidc_token(azp="some-other-app")).status_code == 401


# --- D-03: overdue reservation issued before the 5-minute job has run -------------------------
@pytest.mark.django_db
def test_d03_overdue_reservation_cannot_be_issued(officer_user, staff_user, make_unit):
    # Expires 24 h 1 min from now: reservable, but already expired at 24 h 2 min.
    unit = make_unit(blood_group="A+", expires_in_hours=24 + 1 / 60)
    req = create_request(staff_user, "Ward A", "P-3001", "A+", 1)
    allocate_request(officer_user, req.id)
    res = Reservation.objects.get(unit=unit)

    set_clock(BASE_NOW + timedelta(hours=24, minutes=2))
    resp = auth_client(officer_user).post(
        f"/api/reservations/{res.id}/issue", {"crossmatch_done": True}, format="json"
    )
    assert resp.status_code == 400
    unit.refresh_from_db()
    assert unit.state == STATE_RESERVED
    run_lapse_and_expiry_job()
    unit.refresh_from_db()
    assert unit.state == "Expired"


# --- D-04: collected_at in the future bypasses the 56-day and deferral rules ------------------
@pytest.mark.django_db
def test_d04_future_donation_date_is_rejected(tech_user, make_donor):
    donor = make_donor(last_donation=BASE_NOW.date() - timedelta(days=5))
    resp = auth_client(tech_user).post(
        f"/api/donors/{donor.id}/donations",
        {"collected_at": (BASE_NOW + timedelta(days=60)).isoformat()},
        format="json",
    )
    assert resp.status_code == 400
    assert not Unit.objects.filter(state=STATE_COLLECTED).exists()


# --- D-05: malformed input must give 400, never 500 -------------------------------------------
@pytest.mark.django_db
@pytest.mark.parametrize(
    "field,value",
    [("weight_kg", "NaN"), ("weight_kg", "99999"), ("reference", "D" * 200), ("name", "n" * 500),
     ("birth_date", "0001-13-01"), ("name", 12345), ("reference", "../../etc/passwd1")],
)
def test_d05_bad_donor_input_returns_400(tech_user, field, value):
    body = {"reference": "D-900001", "name": "Test Donor", "blood_group": "O+",
            "birth_date": "1990-01-01", "weight_kg": "70"}
    body[field] = value
    client = auth_client(tech_user)
    client.raise_request_exception = False
    assert client.post("/api/donors", body, format="json").status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize("field,value", [("patient_ref", "P" + "1" * 200), ("ward", "W" * 300)])
def test_d05_overlong_request_input_returns_400(staff_user, field, value):
    body = {"ward": "Ward A", "patient_ref": "P-77310", "blood_group": "O+", "units_needed": 1}
    body[field] = value
    client = auth_client(staff_user)
    client.raise_request_exception = False
    assert client.post("/api/requests", body, format="json").status_code == 400


# --- D-13: list calls return only the rows a screen shows --------------------------------------
@pytest.mark.django_db
def test_d13_list_limit(officer_user, make_unit):
    for _ in range(3):
        make_unit(blood_group="A+")
    client = auth_client(officer_user)
    assert len(client.get("/api/units?limit=2").data) == 2
    assert len(client.get("/api/units").data) == 3
    for bad in ("0", "-1", "abc", "301", "\u0663"):
        assert client.get("/api/units", {"limit": bad}).status_code == 400


# --- D-08: a patient name typed into the reference field --------------------------------------
@pytest.mark.django_db
@pytest.mark.parametrize("ref", ["Ahmad Khalil", "Ahmad", "أحمد"])
def test_d08_patient_name_is_rejected_as_reference(staff_user, ref):
    body = {"ward": "Ward A", "patient_ref": ref, "blood_group": "O+", "units_needed": 1}
    assert auth_client(staff_user).post("/api/requests", body, format="json").status_code == 400


# --- D-09: the audit log is insert-only in the database itself --------------------------------
@pytest.mark.django_db
@pytest.mark.parametrize(
    "sql", ["UPDATE bb_audit_entry SET action = 'x'", "DELETE FROM bb_audit_entry"]
)
def test_d09_database_rejects_audit_changes(sql):
    if connection.vendor != "postgresql":
        pytest.skip("PostgreSQL trigger")
    AuditEntry.objects.create(
        action="donation", target_type="unit", target_id="1", timestamp=BASE_NOW
    )
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cur:
        cur.execute(sql)
    assert AuditEntry.objects.filter(action="donation").count() == 1
