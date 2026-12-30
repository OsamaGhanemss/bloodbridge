"""T-18 OWASP Top 10, NFR-03/05 privacy & auth security tests, and full API CRUD coverage."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from django.conf import settings

from apps.donations.models import STATE_AVAILABLE, STATE_COLLECTED
from apps.notifications.models import Notification
from tests.conftest import BASE_NOW, auth_client


def _collect_all_keys(obj) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k).lower())
            keys |= _collect_all_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            keys |= _collect_all_keys(item)
    return keys


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        "' OR 1=1 --",
        '"; DROP TABLE bb_unit; --',
        "1 UNION SELECT * FROM bb_user --",
    ],
)
def test_t18_sql_injection_inputs_handled_safely(
    tech_user, officer_user, staff_user, admin_user, payload
):
    assert auth_client(tech_user).get(f"/api/donors?search={payload}").status_code == 200
    assert auth_client(officer_user).get(f"/api/units?search={payload}").status_code == 200
    assert auth_client(officer_user).get(f"/api/requests?search={payload}").status_code == 200
    assert auth_client(admin_user).get(f"/api/audit?unit_id={payload}").status_code == 200

    # Free text (ward) is stored verbatim through a parameterized query
    body = {"ward": payload, "patient_ref": "P-6601", "blood_group": "O+", "units_needed": 1}
    resp = auth_client(staff_user).post("/api/requests", body, format="json")
    assert resp.status_code == 201
    assert resp.data["ward"] == payload

    # The patient reference accepts reference numbers only (D-08)
    body = {"ward": "Ward A", "patient_ref": payload, "blood_group": "O+", "units_needed": 1}
    assert auth_client(staff_user).post("/api/requests", body, format="json").status_code == 400


@pytest.mark.django_db
def test_t18_invalid_expired_and_tampered_tokens_return_401(tech_user):
    client = auth_client(None)

    # Malformed header
    client.credentials(HTTP_AUTHORIZATION="Basic dXNlcjpwYXNz")
    assert client.get("/api/me").status_code == 401

    # Expired token
    expired_payload = {
        "sub": tech_user.oidc_sub,
        "preferred_username": tech_user.username,
        "realm_access": {"roles": [tech_user.role]},
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
        "iss": "bloodbridge-mock-oidc",
    }
    expired_token = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm="HS256")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired_token}")
    assert client.get("/api/me").status_code == 401

    # Tampered signature
    bad_sig_token = jwt.encode(
        {
            "sub": tech_user.oidc_sub,
            "realm_access": {"roles": [tech_user.role]},
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iss": "bloodbridge-mock-oidc",
        },
        "wrong-signing-key-that-is-long-enough",
        algorithm="HS256",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {bad_sig_token}")
    assert client.get("/api/me").status_code == 401


@pytest.mark.django_db
def test_t18_security_headers_and_audit_readonly_http_methods(admin_user):
    client = auth_client(admin_user)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get("X-Content-Type-Options") == "nosniff"
    assert resp.get("X-Frame-Options") == "DENY"
    assert resp.get("Referrer-Policy") == "same-origin"

    # Admin audit log endpoint must reject mutating HTTP methods
    for method in ("post", "put", "patch", "delete"):
        mut = getattr(client, method)("/api/audit", {}, format="json")
        assert mut.status_code == 405, f"{method.upper()} /api/audit returned {mut.status_code}"


@pytest.mark.django_db
def test_t18_no_restricted_health_or_password_keys_leak(
    tech_user, officer_user, staff_user, make_donor, make_unit
):
    donor = make_donor(blood_group="O-", deferred_until=BASE_NOW.date() + timedelta(days=30))
    make_unit(blood_group="O-", state=STATE_AVAILABLE, donor=donor)
    forbidden = {"hiv", "hbv", "hcv", "syphilis", "deferred_until", "password", "patient_name"}

    for client, url in [
        (auth_client(officer_user), "/api/units"),
        (auth_client(officer_user), "/api/dashboard/stock"),
        (auth_client(officer_user), "/api/requests"),
        (auth_client(staff_user), "/api/requests"),
        (auth_client(tech_user), "/api/version"),
        (auth_client(tech_user), "/api/compatibility"),
    ]:
        resp = client.get(url)
        assert resp.status_code == 200
        leaked = forbidden & _collect_all_keys(resp.data)
        assert not leaked, f"Sensitive keys leaked from {url}: {leaked}"


@pytest.mark.django_db
def test_full_api_end_to_end_crud_and_new_endpoints(
    tech_user, officer_user, staff_user, admin_user
):
    tc = auth_client(tech_user)
    oc = auth_client(officer_user)
    sc = auth_client(staff_user)
    ac = auth_client(admin_user)

    # Compatibility endpoint
    compat = tc.get("/api/compatibility")
    assert compat.status_code == 200
    assert len(compat.data["blood_groups"]) == 8
    assert len(compat.data["table"]["O-"]) == 8

    # Register donor via API
    d_resp = tc.post(
        "/api/donors",
        {
            "reference": "D-API-001",
            "name": "API Donor",
            "blood_group": "A+",
            "birth_date": "1995-03-10",
            "weight_kg": "68.5",
        },
        format="json",
    )
    assert d_resp.status_code == 201
    donor_id = d_resp.data["id"]

    # Record donation via API
    u_resp = tc.post(
        f"/api/donors/{donor_id}/donations",
        {"collected_at": BASE_NOW.isoformat()},
        format="json",
    )
    assert u_resp.status_code == 201
    unit_id = u_resp.data["id"]
    assert u_resp.data["state"] == STATE_COLLECTED
    assert u_resp.data["has_screening"] is False

    # Bad datetime rejected with 400
    bad_dt = tc.post(
        f"/api/donors/{donor_id}/donations",
        {"collected_at": "not-a-date"},
        format="json",
    )
    assert bad_dt.status_code == 400

    # Record & fetch screening via API
    scr_resp = tc.post(
        f"/api/units/{unit_id}/screening",
        {
            "hiv": "negative",
            "hbv": "negative",
            "hcv": "negative",
            "syphilis": "negative",
            "confirmed_group": "A+",
        },
        format="json",
    )
    assert scr_resp.status_code == 201
    assert scr_resp.data["unit_state"] == STATE_AVAILABLE

    scr_get = oc.get(f"/api/units/{unit_id}/screening")
    assert scr_get.status_code == 200
    assert scr_get.data["confirmed_group"] == "A+"

    # Unit search & has_screening filter
    u_search = oc.get("/api/units?has_screening=true&search=D-API-001")
    assert u_search.status_code == 200
    assert len(u_search.data) == 1
    assert u_search.data[0]["has_screening"] is True

    # Staff creates emergency request via API
    req_resp = sc.post(
        "/api/requests",
        {
            "ward": "Ward A",
            "patient_ref": "P-API-99",
            "blood_group": "A+",
            "units_needed": 1,
            "urgency": "emergency",
        },
        format="json",
    )
    assert req_resp.status_code == 201
    req_id = req_resp.data["id"]

    # Officer filters emergency requests
    filtered = oc.get("/api/requests?urgency=emergency&search=P-API-99")
    assert filtered.status_code == 200
    assert len(filtered.data) == 1

    # Officer allocates and issues via API
    alloc_resp = oc.post(f"/api/requests/{req_id}/allocate", {}, format="json")
    assert alloc_resp.status_code == 200
    assert alloc_resp.data["reserved_now"] == 1
    res_id = alloc_resp.data["reservations"][0]["id"]

    issue_resp = oc.post(
        f"/api/reservations/{res_id}/issue",
        {"crossmatch_done": True},
        format="json",
    )
    assert issue_resp.status_code == 200
    assert issue_resp.data["request_state"] == "Fulfilled"

    # Officer notifications: mark one read & mark all read
    off_notifs = Notification.objects.filter(user=officer_user)
    assert off_notifs.exists()
    first_notif_id = off_notifs.first().id
    mark_one = oc.post(f"/api/notifications/{first_notif_id}/read", {}, format="json")
    assert mark_one.status_code == 200
    read_all = oc.post("/api/notifications/read-all", {}, format="json")
    assert read_all.status_code == 200

    # Admin filters audit log by unit_id and action
    audit_resp = ac.get(f"/api/audit?unit_id={unit_id}")
    assert audit_resp.status_code == 200
    assert [a["action"] for a in audit_resp.data] == ["donation", "screening", "reserve", "issue"]
    filtered_audit = ac.get(f"/api/audit?action=issue&target_type=unit&target_id={unit_id}")
    assert filtered_audit.status_code == 200

    # Discard endpoint for a fresh unit
    u2_resp = tc.post(f"/api/donors/{donor_id}/donations", {}, format="json")
    # 56-day interval rejects immediate re-donation
    assert u2_resp.status_code == 400
    # Create second donor to test discard API
    d2_resp = tc.post(
        "/api/donors",
        {
            "reference": "D-API-002",
            "name": "API Donor 2",
            "blood_group": "B+",
            "birth_date": "1990-01-01",
            "weight_kg": "75",
        },
        format="json",
    )
    u3 = tc.post(f"/api/donors/{d2_resp.data['id']}/donations", {}, format="json")
    tc.post(
        f"/api/units/{u3.data['id']}/screening",
        {
            "hiv": "negative",
            "hbv": "negative",
            "hcv": "negative",
            "syphilis": "negative",
            "confirmed_group": "B+",
        },
        format="json",
    )
    disc = oc.post(
        f"/api/units/{u3.data['id']}/discard",
        {"reason": "Seal damage"},
        format="json",
    )
    assert disc.status_code == 200
    assert disc.data["state"] == "Discarded"
