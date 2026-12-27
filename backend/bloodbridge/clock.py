"""Injectable UTC clock so time-dependent rules and jobs are deterministically testable."""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone

_OVERRIDE_NOW: datetime | None = None


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_now() -> datetime:
    """Return the current UTC datetime (or the frozen override if set)."""
    if _OVERRIDE_NOW is not None:
        return _OVERRIDE_NOW
    return datetime.now(timezone.utc)


def set_clock(dt: datetime) -> None:
    """Set a fixed UTC datetime for tests or simulations."""
    global _OVERRIDE_NOW
    _OVERRIDE_NOW = _ensure_utc(dt)


def reset_clock() -> None:
    """Restore real wall-clock time."""
    global _OVERRIDE_NOW
    _OVERRIDE_NOW = None


@contextmanager
def freeze_time(dt: datetime) -> Generator[datetime, None, None]:
    """Context manager that temporarily freezes ``get_now()`` to ``dt``."""
    global _OVERRIDE_NOW
    previous = _OVERRIDE_NOW
    set_clock(dt)
    try:
        yield _ensure_utc(dt)
    finally:
        _OVERRIDE_NOW = previous
