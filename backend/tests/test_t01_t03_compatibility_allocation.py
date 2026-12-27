"""T-01 Exhaustive 64-pair compatibility, T-02 Allocation order, T-03 24-hour exclusion."""

import pytest

from apps.allocation.services import allocate_request
from apps.core.compatibility import (
    BLOOD_GROUPS,
    COMPATIBILITY_TABLE,
    compatible_donor_groups_for,
    is_compatible,
)
from apps.requests.services import create_request


def _antigen_oracle(donor_group: str, patient_group: str) -> bool:
    """Independent antigen-based compatibility oracle (PMP 16.4, T-01).

    A donor is compatible if the donor's ABO antigens are all present in the patient's group
    and either the donor is RhD-negative or the patient is RhD-positive.
    """
    def parse(group: str) -> tuple[set[str], bool]:
        rh_pos = group.endswith("+")
        abo = group[:-1]
        antigens: set[str] = set()
        if "A" in abo:
            antigens.add("A")
        if "B" in abo:
            antigens.add("B")
        return antigens, rh_pos

    d_antigens, d_rh = parse(donor_group)
    p_antigens, p_rh = parse(patient_group)
    return d_antigens.issubset(p_antigens) and (not d_rh or p_rh)


# T-01: Exhaustive 64-pair check against signed table AND independent antigen oracle
def test_t01_exhaustive_64_pair_compatibility():
    compatible_count = 0
    incompatible_count = 0

    for donor in BLOOD_GROUPS:
        for patient in BLOOD_GROUPS:
            table_result = patient in COMPATIBILITY_TABLE[donor]
            fn_result = is_compatible(donor, patient)
            oracle_result = _antigen_oracle(donor, patient)

            assert fn_result == table_result, f"Mismatch vs table for {donor} -> {patient}"
            assert fn_result == oracle_result, (
                f"Mismatch vs antigen oracle for {donor} -> {patient}"
            )

            if fn_result:
                compatible_count += 1
            else:
                incompatible_count += 1

    assert compatible_count == 27
    assert incompatible_count == 37
    assert is_compatible("XX", "O+") is False
    assert is_compatible("O-", "YY") is False


def test_t02_compatible_donor_substitution_order():
    # AB+: exact match first, then fewest-recipients-first (1, 2, 4, 8)
    order = compatible_donor_groups_for("AB+")
    assert order[0] == "AB+"
    assert set(order[1:4]) == {"A+", "B+", "AB-"}
    assert set(order[4:7]) == {"A-", "B-", "O+"}
    assert order[-1] == "O-"


@pytest.mark.django_db
def test_t02_allocation_order_same_group_then_fewest_recipients_then_earliest_expiry(
    staff_user, officer_user, make_unit
):
    # Request 4 units of A+
    u_o_neg_earliest = make_unit(blood_group="O-", expires_in_hours=24 * 5)
    u_a_neg = make_unit(blood_group="A-", expires_in_hours=24 * 6)
    u_a_pos_late = make_unit(blood_group="A+", expires_in_hours=24 * 25)
    u_a_pos_early = make_unit(blood_group="A+", expires_in_hours=24 * 10)
    u_b_pos_incompat = make_unit(blood_group="B+", expires_in_hours=24 * 3)  # incompatible

    req = create_request(staff_user, "Ward A", "P-1001", "A+", 4, "routine")
    result = allocate_request(officer_user, req.id)

    chosen_ids = [r.unit_id for r in result["reservations"]]
    assert chosen_ids == [u_a_pos_early.id, u_a_pos_late.id, u_a_neg.id, u_o_neg_earliest.id]
    assert u_b_pos_incompat.id not in chosen_ids
    assert result["request_state"] == "Reserved"
    assert result["shortage"] == 0


@pytest.mark.django_db
def test_t03_24_hour_expiry_exclusion_boundary(staff_user, officer_user, make_unit):
    u_23h = make_unit(blood_group="O+", expires_in_hours=23)
    u_24h_exact = make_unit(blood_group="O+", expires_in_hours=24)
    u_24h_1m = make_unit(blood_group="O+", expires_in_hours=24 + (1 / 60))

    req = create_request(staff_user, "Ward A", "P-1002", "O+", 3, "routine")
    result = allocate_request(officer_user, req.id)

    chosen_ids = [r.unit_id for r in result["reservations"]]
    assert chosen_ids == [u_24h_1m.id]
    assert u_23h.id not in chosen_ids
    assert u_24h_exact.id not in chosen_ids
    assert result["request_state"] == "Partially reserved"
    assert result["shortage"] == 2
