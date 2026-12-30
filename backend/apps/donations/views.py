"""Donations & Units endpoints (FR-03, FR-10, FR-13, FR-17, FR-18)."""

from datetime import datetime

from django.db.models import Exists, OuterRef, Q
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_BANK_OFFICER, ROLE_LAB_TECHNICIAN
from apps.accounts.permissions import require_roles
from apps.core.exceptions import RuleViolationError
from apps.core.validation import row_limit
from apps.donations.models import STATE_COLLECTED, Unit
from apps.donations.services import discard_unit, record_donation
from apps.screening.models import ScreeningResult


class UnitSerializer(serializers.ModelSerializer):
    """Unit view containing NO donor health data (NFR-05)."""

    donor_reference = serializers.CharField(source="donor.reference", read_only=True)
    label = serializers.SerializerMethodField()
    has_screening = serializers.SerializerMethodField()

    class Meta:
        model = Unit
        fields = [
            "id",
            "label",
            "donor_id",
            "donor_reference",
            "blood_group",
            "collected_at",
            "expires_at",
            "state",
            "discard_reason",
            "has_screening",
        ]
        read_only_fields = fields

    def get_label(self, obj: Unit) -> str:
        return f"U-{obj.id:06d}"

    def get_has_screening(self, obj: Unit) -> bool:
        annotated = getattr(obj, "_has_screening", None)
        if annotated is not None:
            return bool(annotated)
        return ScreeningResult.objects.filter(unit_id=obj.id).exists()


class RecordDonationView(APIView):
    """POST /api/donors/{id}/donations — record a new donation creating a Collected unit."""

    permission_classes = [require_roles(ROLE_LAB_TECHNICIAN, ROLE_BANK_OFFICER)]

    def post(self, request, donor_id: int):
        collected_at = None
        raw_dt = request.data.get("collected_at")
        if raw_dt:
            try:
                collected_at = datetime.fromisoformat(str(raw_dt).replace("Z", "+00:00"))
            except ValueError as exc:
                raise RuleViolationError(
                    "collected_at must be ISO-8601 datetime.", code="invalid_datetime"
                ) from exc

        unit = record_donation(actor=request.user, donor_id=donor_id, collected_at=collected_at)
        return Response(UnitSerializer(unit).data, status=status.HTTP_201_CREATED)


class UnitListView(APIView):
    """GET /api/units?state=&blood_group= — list units with no donor health data."""

    permission_classes = [require_roles(ROLE_LAB_TECHNICIAN, ROLE_BANK_OFFICER)]

    def get(self, request):
        qs = Unit.objects.select_related("donor").annotate(
            _has_screening=Exists(ScreeningResult.objects.filter(unit_id=OuterRef("pk")))
        )
        state = request.query_params.get("state")
        blood_group = request.query_params.get("blood_group")
        search = request.query_params.get("search", "").strip()
        has_screening = request.query_params.get("has_screening")

        if state:
            qs = qs.filter(state=state)
        if blood_group:
            qs = qs.filter(blood_group=blood_group)
        if has_screening == "true":
            qs = qs.filter(_has_screening=True)
        elif has_screening == "false":
            qs = qs.filter(_has_screening=False)
        if search:
            normalized = search.upper().lstrip("U-").lstrip("0")
            q_filter = Q(donor__reference__icontains=search)
            if normalized.isdigit():
                q_filter |= Q(id=int(normalized))
            qs = qs.filter(q_filter)

        if state == STATE_COLLECTED:
            qs = qs.order_by("-collected_at", "-id")
        else:
            qs = qs.order_by("expires_at", "id")

        return Response(UnitSerializer(qs[: row_limit(request, 300)], many=True).data)


class DiscardUnitView(APIView):
    """POST /api/units/{id}/discard — officer discards damaged unit (FR-13, FR-17)."""

    permission_classes = [require_roles(ROLE_BANK_OFFICER)]

    def post(self, request, unit_id: int):
        result = discard_unit(
            actor=request.user,
            unit_id=unit_id,
            reason=request.data.get("reason", ""),
        )
        return Response(result, status=status.HTTP_200_OK)
