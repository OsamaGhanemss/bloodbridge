"""Health and version endpoints (PMP 5.9, PMP 14.3)."""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import require_roles
from apps.core.compatibility import (
    BLOOD_GROUPS,
    COMPATIBILITY_TABLE,
    get_compatibility_table_hash,
)
from bloodbridge import rules


class HealthView(APIView):
    """Lightweight liveness probe for Docker/nginx health checks."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class VersionView(APIView):
    """GET /api/version — release, rule-parameter version, and compatibility table hash."""

    permission_classes = [
        require_roles("lab_technician", "bank_officer", "hospital_staff", "admin")
    ]

    def get(self, request):
        return Response(
            {
                "version": rules.APP_VERSION,
                "rule_params_version": rules.RULE_PARAMS_VERSION,
                "compatibility_table_hash": get_compatibility_table_hash(),
                "soon_expiring_days": rules.SOON_EXPIRING_DAYS,
            }
        )


class CompatibilityTableView(APIView):
    """GET /api/compatibility — read-only signed red-cell compatibility matrix (PMP 5.6)."""

    permission_classes = [
        require_roles("lab_technician", "bank_officer", "hospital_staff", "admin")
    ]

    def get(self, request):
        return Response(
            {
                "blood_groups": list(BLOOD_GROUPS),
                "table": {
                    donor: list(recipients)
                    for donor, recipients in COMPATIBILITY_TABLE.items()
                },
                "hash": get_compatibility_table_hash(),
                "rule": (
                    "Same group first, then fewest-compatible-recipients-first, "
                    "earliest expiry first; units expiring within 24 h excluded"
                ),
            }
        )
