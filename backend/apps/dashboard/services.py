"""Inventory dashboard aggregation service (FR-10, PMP 5.8 heartbeat check)."""

from datetime import timedelta

from django.db.models import Count, Q

from apps.core.compatibility import BLOOD_GROUPS
from apps.dashboard.models import StockLevel
from apps.donations.models import STATE_AVAILABLE, STATE_RESERVED, Unit
from apps.jobs.models import JobHeartbeat
from apps.jobs.services import HEARTBEAT_JOB_NAME
from bloodbridge import rules
from bloodbridge.clock import get_now


def get_stock_dashboard(soon_expiring_days: int | None = None) -> dict:
    """Compute live stock counts per blood group and job heartbeat status."""
    now = get_now()
    window_days = rules.SOON_EXPIRING_DAYS if soon_expiring_days is None else soon_expiring_days
    soon_cutoff = now + timedelta(days=window_days)

    minimums = {s.blood_group: s.minimum for s in StockLevel.objects.all()}

    agg_rows = (
        Unit.objects.values("blood_group")
        .annotate(
            available=Count("id", filter=Q(state=STATE_AVAILABLE)),
            reserved=Count("id", filter=Q(state=STATE_RESERVED)),
            expiring_soon=Count(
                "id",
                filter=Q(state=STATE_AVAILABLE, expires_at__gt=now, expires_at__lte=soon_cutoff),
            ),
        )
    )
    by_group = {row["blood_group"]: row for row in agg_rows}

    groups_data = []
    for bg in BLOOD_GROUPS:
        row = by_group.get(bg, {"available": 0, "reserved": 0, "expiring_soon": 0})
        minimum = minimums.get(bg, 0)
        groups_data.append(
            {
                "blood_group": bg,
                "available": row["available"],
                "reserved": row["reserved"],
                "expiring_soon": row["expiring_soon"],
                "minimum": minimum,
                "below_minimum": row["available"] < minimum,
            }
        )

    hb = JobHeartbeat.objects.filter(job_name=HEARTBEAT_JOB_NAME).first()
    stale_threshold = now - timedelta(minutes=rules.HEARTBEAT_STALE_MINUTES)
    heartbeat = {
        "last_run_at": hb.last_run_at.isoformat() if hb else None,
        "stale": hb is None or hb.last_run_at < stale_threshold,
        "details": hb.details if hb else {},
    }

    return {
        "as_of": now.isoformat(),
        "soon_expiring_days": window_days,
        "groups": groups_data,
        "heartbeat": heartbeat,
    }
