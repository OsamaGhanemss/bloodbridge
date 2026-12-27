"""Donor endpoints: POST/GET /api/donors, GET /api/donors/{id} (FR-02, NFR-05)."""

from datetime import date

from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_BANK_OFFICER, ROLE_LAB_TECHNICIAN
from apps.accounts.permissions import require_roles
from apps.core.exceptions import RuleViolationError
from apps.donors.models import Donor
from apps.donors.services import register_donor


class DonorSerializer(serializers.ModelSerializer):
    """Includes restricted deferred_until field; endpoint restricted to technician & officer."""

    class Meta:
        model = Donor
        fields = [
            "id",
            "reference",
            "name",
            "blood_group",
            "birth_date",
            "weight_kg",
            "last_donation",
            "deferred_until",
            "created_at",
        ]
        read_only_fields = ["id", "last_donation", "deferred_until", "created_at"]


class DonorListCreateView(APIView):
    """GET/POST /api/donors — restricted strictly to lab technician and bank officer."""

    permission_classes = [require_roles(ROLE_LAB_TECHNICIAN, ROLE_BANK_OFFICER)]

    def get(self, request):
        qs = Donor.objects.all()
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(reference__icontains=search) | qs.filter(name__icontains=search)
        return Response(DonorSerializer(qs[:200], many=True).data)

    def post(self, request):
        raw_birth = request.data.get("birth_date")
        if not raw_birth:
            raise RuleViolationError("birth_date is required.", code="missing_birth_date")
        try:
            birth_date = date.fromisoformat(str(raw_birth))
        except ValueError as exc:
            raise RuleViolationError(
                "birth_date must be YYYY-MM-DD.", code="invalid_birth_date"
            ) from exc

        donor = register_donor(
            actor=request.user,
            reference=request.data.get("reference", ""),
            name=request.data.get("name", ""),
            blood_group=request.data.get("blood_group", ""),
            birth_date=birth_date,
            weight_kg=request.data.get("weight_kg"),
        )
        return Response(DonorSerializer(donor).data, status=status.HTTP_201_CREATED)


class DonorDetailView(APIView):
    """GET /api/donors/{id} — restricted strictly to lab technician and bank officer."""

    permission_classes = [require_roles(ROLE_LAB_TECHNICIAN, ROLE_BANK_OFFICER)]

    def get(self, request, donor_id: int):
        donor = get_object_or_404(Donor, id=donor_id)
        return Response(DonorSerializer(donor).data)
