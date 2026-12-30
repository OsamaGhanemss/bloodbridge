"""Ward request endpoints: GET/POST /api/requests, POST /api/requests/{id}/cancel."""

from django.db.models import Q
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_BANK_OFFICER, ROLE_HOSPITAL_STAFF
from apps.accounts.permissions import require_roles
from apps.allocation.models import Reservation
from apps.core.validation import row_limit
from apps.requests.models import BloodRequest
from apps.requests.services import cancel_request, create_request


class ReservationSummarySerializer(serializers.ModelSerializer):
    unit_label = serializers.SerializerMethodField()
    unit_blood_group = serializers.CharField(source="unit.blood_group", read_only=True)
    unit_expires_at = serializers.DateTimeField(source="unit.expires_at", read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id",
            "unit_id",
            "unit_label",
            "unit_blood_group",
            "unit_expires_at",
            "reserved_at",
            "reserved_until",
            "status",
            "crossmatch_confirmed",
            "issued_at",
        ]
        read_only_fields = fields

    def get_unit_label(self, obj: Reservation) -> str:
        return f"U-{obj.unit_id:06d}"


class BloodRequestSerializer(serializers.ModelSerializer):
    label = serializers.SerializerMethodField()
    requested_by_username = serializers.CharField(source="requested_by.username", read_only=True)
    reservations = ReservationSummarySerializer(many=True, read_only=True)

    class Meta:
        model = BloodRequest
        fields = [
            "id",
            "label",
            "ward",
            "patient_ref",
            "blood_group",
            "units_needed",
            "urgency",
            "state",
            "requested_by_username",
            "created_at",
            "reservations",
        ]
        read_only_fields = fields

    def get_label(self, obj: BloodRequest) -> str:
        return f"R-{obj.id:04d}"


class RequestListCreateView(APIView):
    """GET/POST /api/requests — hospital staff (own requests) and bank officers (all requests)."""

    permission_classes = [require_roles(ROLE_HOSPITAL_STAFF, ROLE_BANK_OFFICER)]

    def get(self, request):
        qs = BloodRequest.objects.select_related("requested_by").prefetch_related(
            "reservations__unit"
        )
        if request.user.role == ROLE_HOSPITAL_STAFF:
            qs = qs.filter(requested_by=request.user)
        state_filter = request.query_params.get("state")
        if state_filter:
            qs = qs.filter(state=state_filter)
        urgency_filter = request.query_params.get("urgency")
        if urgency_filter:
            qs = qs.filter(urgency=urgency_filter)
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(patient_ref__icontains=search) | Q(ward__icontains=search)
            )
        return Response(BloodRequestSerializer(qs[: row_limit(request, 200)], many=True).data)

    def post(self, request):
        req = create_request(
            actor=request.user,
            ward=request.data.get("ward", ""),
            patient_ref=request.data.get("patient_ref", ""),
            blood_group=request.data.get("blood_group", ""),
            units_needed=request.data.get("units_needed"),
            urgency=request.data.get("urgency", "routine"),
        )
        return Response(BloodRequestSerializer(req).data, status=status.HTTP_201_CREATED)


class CancelRequestView(APIView):
    """POST /api/requests/{id}/cancel — requesting staff member or bank officer."""

    permission_classes = [require_roles(ROLE_HOSPITAL_STAFF, ROLE_BANK_OFFICER)]

    def post(self, request, request_id: int):
        req, released = cancel_request(actor=request.user, request_id=request_id)
        data = BloodRequestSerializer(req).data
        data["released_units"] = released
        return Response(data, status=status.HTTP_200_OK)
