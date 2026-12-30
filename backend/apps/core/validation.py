"""Input checks shared by the services, so malformed input is a 400 and never a database error."""

import re

from apps.core.exceptions import RuleViolationError

# A reference number such as D-002001 or P-77310: letters, digits, "-" and "/", with a digit in it
REFERENCE_PATTERN = re.compile(r"(?=.*[0-9])[A-Za-z0-9/-]+")


def clean_text(value, label: str, max_length: int) -> str:
    """Return ``value`` stripped, or raise if it is not text or is longer than its column."""
    if value is None:
        return ""
    if not isinstance(value, str) or "\x00" in value:
        raise RuleViolationError(f"{label} must be text.", code="invalid_text")
    value = value.strip()
    if len(value) > max_length:
        raise RuleViolationError(
            f"{label} is too long (at most {max_length} characters).", code="text_too_long"
        )
    return value


def row_limit(request, maximum: int) -> int:
    """Rows to return for a list call: ``?limit=`` between 1 and ``maximum`` (the default)."""
    raw = request.query_params.get("limit")
    if raw is None:
        return maximum
    if not raw.isascii() or not raw.isdigit() or not 1 <= int(raw) <= maximum:
        raise RuleViolationError(
            f"limit must be a whole number from 1 to {maximum}.", code="invalid_limit"
        )
    return int(raw)
