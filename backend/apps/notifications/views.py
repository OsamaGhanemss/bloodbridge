"""Notifications endpoints: GET /api/notifications, POST /api/notifications/{id}/read."""

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ALL_ROLES
from apps.accounts.permissions import require_roles
from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "message", "is_read", "created_at"]
        read_only_fields = fields


class NotificationListView(APIView):
    """GET /api/notifications — returns notifications for the current user."""

    permission_classes = [require_roles(*ALL_ROLES)]

    def get(self, request):
        qs = Notification.objects.filter(user=request.user)[:100]
        return Response(NotificationSerializer(qs, many=True).data)


class NotificationMarkReadView(APIView):
    """POST /api/notifications/{id}/read — marks the current user's notification as read."""

    permission_classes = [require_roles(*ALL_ROLES)]

    def post(self, request, notification_id: int):
        notif = get_object_or_404(Notification, id=notification_id, user=request.user)
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notif).data)


class NotificationMarkAllReadView(APIView):
    """POST /api/notifications/read-all — marks all of the current user's notifications read."""

    permission_classes = [require_roles(*ALL_ROLES)]

    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True
        )
        return Response({"marked_read": updated})
