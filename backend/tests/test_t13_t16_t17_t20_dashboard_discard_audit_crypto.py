"""T-13 Dashboard reconciliation, T-16 Discard/replace, T-17 Audit log, T-20 Encryption at rest."""

from datetime import date, timedelta

import pytest
from django.db import connection

from apps.allocation.services import allocate_request, issue_reservation
from apps.audit.models import AuditEntry
from apps.core.encryption import CIPHERTEXT_PREFIX
from apps.core.exceptions import RuleViolationError
from apps.dashboard.models import StockLevel
from apps.dashboard.services import get_stock_dashboard
from apps.donations.models import STATE_AVAILABLE, STATE_DISCARDED, STATE_RESERVED
from apps.donations.services import discard_unit, record_donation
from apps.jobs.services import run_lapse_and_expiry_job
from apps.notifications.models import Notification
from apps.requests.services import create_request
from apps.screening.services import record_screening
from bloodbridge.clock import set_clock
from tests.conftest import BASE_NOW, auth_client


@pytest.mark.django_db
def test_t13_dashboard_counts_reconcile_and_heartbeat_stale(make_unit):
    StockLevel.objects.create(blood_group="O-", minimum=3)
    make_unit(blood_group="O-", state=STATE_AVAILABLE, expires_in_hours=24 * 3)  # expiring soon
    make_unit(blood_group="O-", state=STATE_AVAILABLE, expires_in_hours=24 * 12)
    make_unit(blood_group="O-", state=STATE_RESERVED, expires_in_hours=24 * 10)

    run_lapse_and_expiry_job()
    dash = get_stock_dashboard(soon_expiring_days=7)
    o_neg = next(g for g in dash["groups"] if g["blood_group"] == "O-")
    assert o_neg["available"] == 2
    assert o_neg["reserved"] == 1
    assert o_neg["expiring_soon"] == 1
    assert o_neg["minimum"] == 3
    assert o_neg["below_minimum"] is True
    assert dash["heartbeat"]["stale"] is False

    # Advance clock past 15-minute threshold -> heartbeat marked stale
    set_clock(BASE_NOW + timedelta(minutes=20))
    dash_stale = get_stock_dashboard(soon_expiring_days=7)
    assert dash_stale["heartbeat"]["stale"] is True


@pytest.mark.django_db
def test_t16_discard_available_and_replace_damaged_reserved(staff_user, officer_user, make_unit):
    u_avail = make_unit(blood_group="A+", expires_in_hours=24 * 10)
    with pytest.raises(RuleViolationError):
        discard_unit(officer_user, u_avail.id, "")

    out = discard_unit(officer_user, u_avail.id, "Broken seal")
    assert out["state"] == STATE_DISCARDED

    # FR-17: discard Reserved unit replaces it automatically
    u_res = make_unit(blood_group="B+", expires_in_hours=24 * 5)
    u_backup = make_unit(blood_group="B+", expires_in_hours=24 * 10)
    req = create_request(staff_user, "Ward A", "P-1601", "B+", 1, "routine")
    allocate_request(officer_user, req.id)

    replace_out = discard_unit(officer_user, u_res.id, "Bag punctured")
    assert replace_out["state"] == STATE_DISCARDED
    assert replace_out["replacement_unit_id"] == u_backup.id
    assert replace_out["shortage"] is False
    assert Notification.objects.filter(user=staff_user, kind="unit_replaced").exists()


@pytest.mark.django_db
def test_t17_audit_log_is_insert_only_and_traces_unit_lifecycle(
    tech_user, officer_user, staff_user, admin_user, make_donor
):
    donor = make_donor(blood_group="O+")
    unit = record_donation(tech_user, donor.id, BASE_NOW)
    record_screening(tech_user, unit.id, "negative", "negative", "negative", "negative", "O+")
    req = create_request(staff_user, "Ward A", "P-1701", "O+", 1, "routine")
    alloc = allocate_request(officer_user, req.id)
    issue_reservation(officer_user, alloc["reservations"][0].id, crossmatch_done=True)

    # Admin can reconstruct the entire history of the unit
    admin_client = auth_client(admin_user)
    resp = admin_client.get(f"/api/audit?unit_id={unit.id}")
    assert resp.status_code == 200
    actions = [entry["action"] for entry in resp.data]
    assert actions == ["donation", "screening", "reserve", "issue"]

    # Insert-only check: modifying or deleting audit entries is forbidden
    entry = AuditEntry.objects.first()
    with pytest.raises(PermissionError):
        entry.action = "tampered"
        entry.save()
    with pytest.raises(PermissionError):
        entry.delete()
    with pytest.raises(PermissionError):
        AuditEntry.objects.filter(id=entry.id).update(action="tampered")
    with pytest.raises(PermissionError):
        AuditEntry.objects.filter(id=entry.id).delete()


@pytest.mark.django_db
def test_t20_screening_and_deferral_are_encrypted_at_rest(tech_user, make_donor):
    donor = make_donor(blood_group="A-")
    unit = record_donation(tech_user, donor.id, BASE_NOW)
    record_screening(tech_user, unit.id, "reactive", "negative", "negative", "negative", "A-")

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT hiv, hbv, hcv, syphilis, confirmed_group "
            "FROM bb_screening_result WHERE unit_id = %s",
            [unit.id],
        )
        raw_screening = cursor.fetchone()

        cursor.execute("SELECT deferred_until FROM bb_donor WHERE id = %s", [donor.id])
        raw_deferred = cursor.fetchone()[0]

    for col in raw_screening:
        assert col.startswith(CIPHERTEXT_PREFIX)
        assert col not in {"reactive", "negative", "A-"}
        assert "reactive" not in col
        assert "negative" not in col

    assert raw_deferred.startswith(CIPHERTEXT_PREFIX)
    expected_date = date(BASE_NOW.year + 1, BASE_NOW.month, BASE_NOW.day)
    assert expected_date.isoformat() not in raw_deferred

    # ORM transparently decrypts for authorized access
    donor.refresh_from_db()
    assert donor.deferred_until == expected_date
