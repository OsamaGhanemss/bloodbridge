"""T-08 RBAC access matrix across every endpoint + zero password column check (NFR-03, NFR-05)."""

import pytest
from django.db import connection
from django.urls import resolve

from apps.donations.models import STATE_AVAILABLE, STATE_COLLECTED
from apps.requests.services import create_request
from tests.conftest import auth_client


@pytest.mark.django_db
def test_t08_zero_password_columns_in_database():
    """Confirm no table anywhere in the database has a password column (FR-01, NFR-03)."""
    with connection.cursor() as cursor:
        table_names = connection.introspection.table_names(cursor)
        for table in table_names:
            desc = connection.introspection.get_table_description(cursor, table)
            col_names = [col.name.lower() for col in desc]
            assert "password" not in col_names, f"Forbidden 'password' column found in {table}"


@pytest.mark.django_db
def test_t08_mock_token_rejects_password_field():
    client = auth_client(None)
    resp = client.post(
        "/api/auth/mock-token", {"username": "tech1", "password": "secret"}, format="json"
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_t08_rbac_matrix_every_endpoint(
    tech_user, officer_user, staff_user, admin_user, make_donor, make_unit
):
    donor = make_donor(blood_group="O+")
    u_collected = make_unit(blood_group="O+", state=STATE_COLLECTED, donor=donor)
    u_avail = make_unit(blood_group="O+", state=STATE_AVAILABLE, donor=donor)
    req = create_request(staff_user, "Ward A", "P-8001", "O+", 1, "routine")

    # Allowed roles on POST routes get 400/404 here (empty body or unknown id): past the role check
    # (method, url, expected_status_by_role_key)
    matrix = [
        ("GET", "/api/me", {"anon": 401, "T": 200, "O": 200, "S": 200, "A": 200}),
        ("GET", "/api/version", {"anon": 401, "T": 200, "O": 200, "S": 200, "A": 200}),
        ("GET", "/api/donors", {"anon": 401, "T": 200, "O": 200, "S": 403, "A": 403}),
        ("GET", f"/api/donors/{donor.id}", {"anon": 401, "T": 200, "O": 200, "S": 403, "A": 403}),
        ("GET", "/api/units", {"anon": 401, "T": 200, "O": 200, "S": 403, "A": 403}),
        ("GET", "/api/dashboard/stock", {"anon": 401, "T": 200, "O": 200, "S": 403, "A": 403}),
        ("GET", "/api/requests", {"anon": 401, "T": 403, "O": 200, "S": 200, "A": 403}),
        ("GET", "/api/notifications", {"anon": 401, "T": 200, "O": 200, "S": 200, "A": 200}),
        ("GET", "/api/audit", {"anon": 401, "T": 403, "O": 403, "S": 403, "A": 200}),
        (
            "POST",
            f"/api/units/{u_collected.id}/screening",
            {"anon": 401, "S": 403, "A": 403},
        ),
        (
            "POST",
            f"/api/requests/{req.id}/allocate",
            {"anon": 401, "T": 403, "S": 403, "A": 403},
        ),
        (
            "POST",
            f"/api/units/{u_avail.id}/discard",
            {"anon": 401, "T": 403, "S": 403, "A": 403},
        ),
        ("GET", "/api/compatibility", {"anon": 401, "T": 200, "O": 200, "S": 200, "A": 200}),
        (
            "GET",
            f"/api/units/{u_collected.id}/screening",
            {"anon": 401, "T": 404, "O": 404, "S": 403, "A": 403},
        ),
        ("POST", "/api/donors", {"anon": 401, "T": 400, "O": 400, "S": 403, "A": 403}),
        (
            "POST",
            "/api/donors/999999/donations",
            {"anon": 401, "T": 404, "O": 404, "S": 403, "A": 403},
        ),
        ("POST", "/api/requests", {"anon": 401, "T": 403, "O": 400, "S": 400, "A": 403}),
        (
            "POST",
            "/api/requests/999999/cancel",
            {"anon": 401, "T": 403, "O": 404, "S": 404, "A": 403},
        ),
        (
            "POST",
            "/api/reservations/999999/issue",
            {"anon": 401, "T": 403, "O": 400, "S": 403, "A": 403},
        ),
        (
            "POST",
            "/api/notifications/999999/read",
            {"anon": 401, "T": 404, "O": 404, "S": 404, "A": 404},
        ),
        (
            "POST",
            "/api/notifications/read-all",
            {"anon": 401, "T": 200, "O": 200, "S": 200, "A": 200},
        ),
    ]

    # Every route except the public health probe and the mock sign-in must appear above
    from bloodbridge.urls import urlpatterns

    public = {"api-health", "api-mock-token"}
    covered = {resolve(url).url_name for _, url, _ in matrix}
    assert {p.name for p in urlpatterns} - public == covered

    users = {
        "anon": None,
        "T": tech_user,
        "O": officer_user,
        "S": staff_user,
        "A": admin_user,
    }

    for method, url, expectations in matrix:
        for role_key, expected in expectations.items():
            client = auth_client(users[role_key])
            if method == "GET":
                resp = client.get(url)
            else:
                resp = client.post(url, {}, format="json")
            assert resp.status_code == expected, (
                f"{method} {url} as {role_key}: expected {expected}, got {resp.status_code}"
            )


@pytest.mark.django_db
def test_t08_mock_token_flow_and_api_me(tech_user):
    anon = auth_client(None)
    token_resp = anon.post("/api/auth/mock-token", {"role": "lab_technician"}, format="json")
    assert token_resp.status_code == 200
    token = token_resp.data["access_token"]

    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    me = anon.get("/api/me")
    assert me.status_code == 200
    assert me.data["role"] == "lab_technician"
