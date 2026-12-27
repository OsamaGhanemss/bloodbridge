"""Red-cell compatibility table — single source of truth (PMP 5.6, PMP 14.1).

Expected: 27 compatible pairs and 37 incompatible pairs across 64 donor x patient combinations.
Changing any cell requires sponsor approval, two reviewers, and a passing 64-pair test (T-01).
"""

import hashlib
import json

BLOOD_GROUPS: tuple[str, ...] = ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+")

BLOOD_GROUP_CHOICES: list[tuple[str, str]] = [(g, g) for g in BLOOD_GROUPS]

# Donor blood group -> tuple of compatible patient blood groups (PMP 5.6)
COMPATIBILITY_TABLE: dict[str, tuple[str, ...]] = {
    "O-": ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"),
    "O+": ("O+", "A+", "B+", "AB+"),
    "A-": ("A-", "A+", "AB-", "AB+"),
    "A+": ("A+", "AB+"),
    "B-": ("B-", "B+", "AB-", "AB+"),
    "B+": ("B+", "AB+"),
    "AB-": ("AB-", "AB+"),
    "AB+": ("AB+",),
}


def is_compatible(donor_group: str, patient_group: str) -> bool:
    """Return True if red cells from ``donor_group`` can be transfused to ``patient_group``."""
    if donor_group not in COMPATIBILITY_TABLE or patient_group not in BLOOD_GROUPS:
        return False
    return patient_group in COMPATIBILITY_TABLE[donor_group]


def recipient_count(donor_group: str) -> int:
    """Number of patient groups a donor group can serve (used to conserve O- and O+)."""
    return len(COMPATIBILITY_TABLE[donor_group])


def compatible_donor_groups_for(patient_group: str) -> list[str]:
    """Return compatible donor groups ordered by allocation preference (PMP 4.3).

    Order:
    1. Exact matching group first.
    2. Substitutes ordered by fewest compatible recipient groups ascending.
    """
    if patient_group not in BLOOD_GROUPS:
        return []
    substitutes = [
        donor
        for donor in BLOOD_GROUPS
        if donor != patient_group and patient_group in COMPATIBILITY_TABLE[donor]
    ]
    substitutes.sort(key=lambda d: (recipient_count(d), BLOOD_GROUPS.index(d)))
    return [patient_group, *substitutes]


def get_compatibility_table_hash() -> str:
    """Return a stable SHA-256 hash identifying the exact compatibility table baseline."""
    canonical = json.dumps(COMPATIBILITY_TABLE, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
