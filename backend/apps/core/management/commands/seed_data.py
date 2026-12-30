"""Deterministic seed script generating PMP 16.2 dataset (2,000 donors, 600 units, 300 requests).

All data is invented. Patients appear strictly as reference numbers (P-xxxxx).
"""

import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from apps.accounts.models import User
from apps.accounts.views import MOCK_USERS
from apps.allocation.models import RES_STATUS_ACTIVE, Reservation
from apps.audit.models import AuditEntry
from apps.core.compatibility import BLOOD_GROUPS
from apps.dashboard.models import StockLevel
from apps.donations.models import (
    STATE_AVAILABLE,
    STATE_COLLECTED,
    STATE_DISCARDED,
    STATE_EXPIRED,
    STATE_RESERVED,
    Unit,
)
from apps.donors.models import Donor
from apps.jobs.models import JobHeartbeat
from apps.jobs.services import HEARTBEAT_JOB_NAME
from apps.notifications.models import Notification
from apps.requests.models import (
    REQ_STATE_OPEN,
    REQ_STATE_PARTIALLY_RESERVED,
    REQ_STATE_RESERVED,
    URGENCY_EMERGENCY,
    URGENCY_ROUTINE,
    BloodRequest,
)
from apps.screening.models import ScreeningResult
from bloodbridge import rules
from bloodbridge.clock import get_now

SEED_MINIMUMS = {
    "O-": 10,
    "O+": 25,
    "A-": 8,
    "A+": 25,
    "B-": 6,
    "B+": 15,
    "AB-": 3,
    "AB+": 5,
}

GROUP_WEIGHTS = [0.09, 0.34, 0.08, 0.24, 0.05, 0.12, 0.02, 0.06]
FIRST_NAMES = [
    "Ahmad", "Lina", "Omar", "Rami", "Nour", "Tareq", "Hana", "Yousef",
    "Dana", "Fadi", "Salma", "Khaled", "Mona", "Zaid", "Rana", "Sami",
]
LAST_NAMES = [
    "Al-Hassan", "Mansour", "Khalil", "Haddad", "Nasser", "Obeidat",
    "Smadi", "Darwish", "Zoubi", "Bani-Ahmad", "Awad", "Khatib",
]
WARDS = ["Ward A - Surgery", "Ward B - Emergency", "Ward C - Oncology", "Ward D - Maternity"]


class Command(BaseCommand):
    help = "Seed invented BloodBridge dataset (2,000 donors, 600 units, 300 requests)."

    def add_arguments(self, parser):
        parser.add_argument("--donors", type=int, default=2000)
        parser.add_argument("--units", type=int, default=600)
        parser.add_argument("--requests", type=int, default=300)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Clear existing dev records before seeding.",
        )

    def handle(self, *args, **options):
        rng = random.Random(options["seed"])
        now = get_now()
        today = now.date()

        if options["reset"]:
            with transaction.atomic():
                ScreeningResult.objects.all().delete()
                Reservation.objects.all().delete()
                BloodRequest.objects.all().delete()
                Unit.objects.all().delete()
                Donor.objects.all().delete()
                Notification.objects.all().delete()
                JobHeartbeat.objects.all().delete()
                with connection.cursor() as cursor:
                    cursor.execute(
                        "TRUNCATE bb_audit_entry"
                        if connection.vendor == "postgresql"
                        else "DELETE FROM bb_audit_entry"
                    )

        # Always ensure demo users and stock minimums exist
        users_by_role = {}
        for role, spec in MOCK_USERS.items():
            # By username: after the first Keycloak sign-in the row carries another oidc_sub
            user, _ = User.objects.get_or_create(username=spec["username"], defaults=spec)
            users_by_role[role] = user

        for bg, minimum in SEED_MINIMUMS.items():
            StockLevel.objects.get_or_create(blood_group=bg, defaults={"minimum": minimum})

        if Donor.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    f"Database has {Donor.objects.count()} donors — skipping bulk seed."
                )
            )
            return

        donor_count = options["donors"]
        unit_count = options["units"]
        request_count = options["requests"]

        with transaction.atomic():
            donors: list[Donor] = []
            for i in range(1, donor_count + 1):
                bg = rng.choices(BLOOD_GROUPS, weights=GROUP_WEIGHTS, k=1)[0]
                age_years = rng.randint(rules.MIN_DONOR_AGE, rules.MAX_DONOR_AGE)
                birth_date = date(
                    today.year - age_years, rng.randint(1, 12), rng.randint(1, 28)
                )
                weight = Decimal(str(round(rng.uniform(52.0, 105.0), 1)))
                last_don = None
                if rng.random() < 0.65:
                    last_don = today - timedelta(days=rng.randint(10, 240))
                donors.append(
                    Donor(
                        reference=f"D-{i:06d}",
                        name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                        blood_group=bg,
                        birth_date=birth_date,
                        weight_kg=weight,
                        last_donation=last_don,
                    )
                )
            Donor.objects.bulk_create(donors, batch_size=500)
            persisted_donors = list(Donor.objects.order_by("id"))

            units: list[Unit] = []
            for idx in range(unit_count):
                donor = persisted_donors[idx % len(persisted_donors)]
                # Spread expiry dates across the 42-day shelf life (mostly Available)
                roll = rng.random()
                if roll < 0.72:
                    state = STATE_AVAILABLE
                    collected_ago_days = rng.randint(1, 40)
                elif roll < 0.84:
                    state = STATE_COLLECTED
                    collected_ago_days = rng.randint(0, 2)
                elif roll < 0.91:
                    state = STATE_RESERVED
                    collected_ago_days = rng.randint(1, 35)
                elif roll < 0.96:
                    state = STATE_DISCARDED
                    collected_ago_days = rng.randint(3, 30)
                else:
                    state = STATE_EXPIRED
                    collected_ago_days = rng.randint(43, 55)

                collected_at = now - timedelta(
                    days=collected_ago_days, hours=rng.randint(0, 23)
                )
                expires_at = collected_at + timedelta(days=rules.UNIT_EXPIRY_DAYS)
                units.append(
                    Unit(
                        donor=donor,
                        blood_group=donor.blood_group,
                        collected_at=collected_at,
                        expires_at=expires_at,
                        state=state,
                        discard_reason=(
                            "Damaged during handling" if state == STATE_DISCARDED else ""
                        ),
                    )
                )
            Unit.objects.bulk_create(units, batch_size=500)

            staff_user = users_by_role["hospital_staff"]
            reqs: list[BloodRequest] = []
            for i in range(1, request_count + 1):
                bg = rng.choices(BLOOD_GROUPS, weights=GROUP_WEIGHTS, k=1)[0]
                urgency = URGENCY_EMERGENCY if rng.random() < 0.15 else URGENCY_ROUTINE
                reqs.append(
                    BloodRequest(
                        ward=rng.choice(WARDS),
                        patient_ref=f"P-{10000 + i}",
                        blood_group=bg,
                        units_needed=rng.randint(1, 4),
                        urgency=urgency,
                        state=REQ_STATE_OPEN,
                        requested_by=staff_user,
                        created_at=now - timedelta(hours=rng.randint(1, 240)),
                    )
                )
            BloodRequest.objects.bulk_create(reqs, batch_size=500)

            # Link every seeded Reserved unit to a real active Reservation on a matching request
            reserved_units = list(Unit.objects.filter(state=STATE_RESERVED).order_by("id"))
            open_reqs = list(BloodRequest.objects.filter(state=REQ_STATE_OPEN).order_by("id"))
            reqs_by_bg: dict[str, list[BloodRequest]] = {}
            for r in open_reqs:
                reqs_by_bg.setdefault(r.blood_group, []).append(r)

            linked_count = 0
            reserved_count_by_req: dict[int, int] = {}
            for u in reserved_units:
                pool = reqs_by_bg.get(u.blood_group, [])
                target_req = next(
                    (
                        r
                        for r in pool
                        if reserved_count_by_req.get(r.id, 0) < r.units_needed
                    ),
                    None,
                )
                if target_req is None:
                    u.state = STATE_AVAILABLE
                    u.save(update_fields=["state"])
                    continue
                Reservation.objects.create(
                    request=target_req,
                    unit=u,
                    reserved_at=now - timedelta(hours=2),
                    reserved_until=now + timedelta(hours=rules.RESERVATION_HOURS - 2),
                    status=RES_STATUS_ACTIVE,
                )
                new_cnt = reserved_count_by_req.get(target_req.id, 0) + 1
                reserved_count_by_req[target_req.id] = new_cnt
                target_req.state = (
                    REQ_STATE_RESERVED
                    if new_cnt >= target_req.units_needed
                    else REQ_STATE_PARTIALLY_RESERVED
                )
                target_req.save(update_fields=["state"])
                linked_count += 1

            # Create 3 sample encrypted ScreeningResult records for Available units
            tech_user = users_by_role["lab_technician"]
            sample_avail = list(Unit.objects.filter(state=STATE_AVAILABLE).order_by("id")[:3])
            for u in sample_avail:
                ScreeningResult.objects.create(
                    unit=u,
                    hiv="negative",
                    hbv="negative",
                    hcv="negative",
                    syphilis="negative",
                    confirmed_group=u.blood_group,
                    recorded_by=tech_user,
                    recorded_at=u.collected_at + timedelta(hours=4),
                )

            # Seed 2 unread emergency alerts for bank officer so the dashboard showcases them
            officer_user = users_by_role["bank_officer"]
            emergency_open = list(
                BloodRequest.objects.filter(urgency=URGENCY_EMERGENCY, state=REQ_STATE_OPEN)[:2]
            )
            for er in emergency_open:
                Notification.objects.create(
                    user=officer_user,
                    kind="emergency_request",
                    message=(
                        f"EMERGENCY request R-{er.id:04d} from {er.ward}: "
                        f"{er.units_needed} x {er.blood_group} for patient ref {er.patient_ref}."
                    ),
                    created_at=er.created_at,
                )

            AuditEntry.objects.create(
                actor_id=users_by_role["admin"].id,
                actor_username="admin1",
                action="seed_data",
                target_type="system",
                target_id="seed-v1",
                details={
                    "donors": donor_count,
                    "units": unit_count,
                    "requests": request_count,
                    "linked_reservations": linked_count,
                    "seed": options["seed"],
                },
                timestamp=now,
            )

            JobHeartbeat.objects.update_or_create(
                job_name=HEARTBEAT_JOB_NAME,
                defaults={"last_run_at": now, "status": "ok", "details": {"seeded": True}},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {donor_count} donors, {unit_count} units, {request_count} requests "
                f"({linked_count} linked reservations), 3 encrypted screening records, "
                f"2 emergency alerts, 8 StockLevel rows, and 4 demo users."
            )
        )
