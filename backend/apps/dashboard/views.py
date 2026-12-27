"""Dashboard endpoint: GET /api/dashboard/stock (FR-10, restricted to T & O)."""

from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_BANK_OFFICER, ROLE_LAB_TECHNICIAN
from apps.accounts.permissions import require_roles
from apps.dashboard.services import get_stock_dashboard


class DashboardStockView(APIView):
    """GET /api/dashboard/stock — available, reserved, expiring soon, minimum levels."""

    permission_classes = [require_roles(ROLE_LAB_TECHNICIAN, ROLE_BANK_OFFICER)]

    def get(self, request):
        return Response(get_stock_dashboard())
