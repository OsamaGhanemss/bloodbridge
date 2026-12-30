"""T-04 Concurrency tests: parallel allocations and partial unique index enforcement."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta

import pytest
from django.db import IntegrityError, connections, transaction

from apps.allocation.models import RES_STATUS_ACTIVE, Reservation
from apps.allocation.services import allocate_request
from apps.core.exceptions import ConflictError, RuleViolationError
from apps.requests.services import create_request
from tests.conftest import BASE_NOW


@pytest.mark.django_db(transaction=True)
def test_t04_partial_unique_index_rejects_second_active_reservation(
    staff_user, make_unit
):
    unit = make_unit(blood_group="O+", expires_in_hours=24 * 10)
    req1 = create_request(staff_user, "Ward A", "P-2001", "O+", 1, "routine")
    req2 = create_request(staff_user, "Ward A", "P-2002", "O+", 1, "routine")

    Reservation.objects.create(
        request=req1,
        unit=unit,
        reserved_at=BASE_NOW,
        reserved_until=BASE_NOW + timedelta(hours=24),
        status=RES_STATUS_ACTIVE,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Reservation.objects.create(
                request=req2,
                unit=unit,
                reserved_at=BASE_NOW,
                reserved_until=BASE_NOW + timedelta(hours=24),
                status=RES_STATUS_ACTIVE,
            )


@pytest.mark.django_db(transaction=True)
def test_t04_parallel_allocations_never_double_reserve(
    staff_user, officer_user, make_unit
):
    """Run repeated rounds of 20 concurrent allocations competing for 3 compatible units."""
    rounds = 100  # PMP 16.4: at least 100 rounds with fresh data
    workers = 20
    units_per_round = 3

    for r in range(rounds):
        pool_units = [
            make_unit(blood_group="A+", expires_in_hours=24 * (10 + i))
            for i in range(units_per_round)
        ]
        pool_ids = {u.id for u in pool_units}
        reqs = [
            create_request(staff_user, "Ward A", f"P-R{r}-{i}", "A+", 1, "routine")
            for i in range(workers)
        ]

        def _attempt(req_id: int):
            try:
                return allocate_request(officer_user, req_id)
            except (ConflictError, RuleViolationError):
                return {"reserved_now": 0}
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [executor.submit(_attempt, req.id) for req in reqs]
            for fut in as_completed(futures):
                fut.result()

        active_res = list(
            Reservation.objects.filter(unit_id__in=pool_ids, status=RES_STATUS_ACTIVE)
        )
        reserved_unit_ids = [res.unit_id for res in active_res]
        assert len(reserved_unit_ids) == units_per_round, f"Round {r}: lost or over-reserved units"
        assert len(set(reserved_unit_ids)) == units_per_round, (
            f"Round {r}: duplicate unit reservation"
        )
        assert set(reserved_unit_ids) == pool_ids
