"""Screening endpoint: POST/GET /api/units/{id}/screening (FR-04, NFR-05)."""

from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_BANK_OFFICER, ROLE_LAB_TECHNICIAN
from apps.accounts.permissions import require_roles
from apps.donations.models import Unit
from apps.screening.models import ScreeningResult
from apps.screening.services import record_screening


class ScreeningResultSerializer(serializers.ModelSerializer):
    recorded_by_username = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = ScreeningResult
        fields = [
            "id",
            "unit_id",
            "hiv",
            "hbv",
            "hcv",
            "syphilis",
            "confirmed_group",
            "recorded_by_username",
            "recorded_at",
        ]
        read_only_fields = fields


class RecordScreeningView(APIView):
    """POST/GET /api/units/{id}/screening — strictly technician and officer only."""

    permission_classes = [require_roles(ROLE_LAB_TECHNICIAN, ROLE_BANK_OFFICER)]

    def get(self, request, unit_id: int):
        unit = get_object_or_404(Unit, id=unit_id)
        screening = get_object_or_404(ScreeningResult, unit=unit)
        return Response(ScreeningResultSerializer(screening).data)

    def post(self, request, unit_id: int):
        screening, unit, outcome = record_screening(
            actor=request.user,
            unit_id=unit_id,
            hiv=request.data.get("hiv", ""),
            hbv=request.data.get("hbv", ""),
            hcv=request.data.get("hcv", ""),
            syphilis=request.data.get("syphilis", ""),
            confirmed_group=request.data.get("confirmed_group", ""),
        )
        return Response(
            {
                "unit_id": unit.id,
                "unit_state": unit.state,
                "outcome": outcome,
                "screening": ScreeningResultSerializer(screening).data,
            },
            status=status.HTTP_201_CREATED,
        )
