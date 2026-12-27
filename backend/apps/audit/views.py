"""Read-only admin audit log endpoint: GET /api/audit (FR-16)."""

from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_ADMIN
from apps.accounts.permissions import require_roles
from apps.audit.models import AuditEntry


class AuditEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEntry
        fields = [
            "id",
            "actor_id",
            "actor_username",
            "action",
            "target_type",
            "target_id",
            "details",
            "timestamp",
        ]
        read_only_fields = fields


class AuditLogListView(APIView):
    """GET /api/audit — admin-only, read-only audit trail with filtering by unit/action/actor."""

    permission_classes = [require_roles(ROLE_ADMIN)]

    def get(self, request):
        qs = AuditEntry.objects.all()

        target_type = request.query_params.get("target_type")
        target_id = request.query_params.get("target_id")
        action = request.query_params.get("action")
        actor_id = request.query_params.get("actor_id")
        unit_id = request.query_params.get("unit_id")

        if target_type:
            qs = qs.filter(target_type=target_type)
        if target_id:
            qs = qs.filter(target_id=str(target_id))
        if action:
            qs = qs.filter(action=action)
        if actor_id:
            qs = qs.filter(actor_id=actor_id)
        if unit_id:
            unit_filter = Q(target_type="unit", target_id=str(unit_id))
            try:
                unit_filter |= Q(details__unit_id=int(unit_id))
            except ValueError:
                pass
            qs = qs.filter(unit_filter)

        entries = qs.order_by("timestamp", "id") if unit_id else qs[:500]
        return Response(AuditEntrySerializer(entries, many=True).data)
