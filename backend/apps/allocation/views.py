"""Allocation & issue endpoints: allocate request and issue reservation (FR-06, FR-07, FR-19)."""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ROLE_BANK_OFFICER
from apps.accounts.permissions import require_roles
from apps.allocation.services import allocate_request, issue_reservation
from apps.requests.views import ReservationSummarySerializer


class AllocateRequestView(APIView):
    """POST /api/requests/{id}/allocate — officer reserves compatible units."""

    permission_classes = [require_roles(ROLE_BANK_OFFICER)]

    def post(self, request, request_id: int):
        result = allocate_request(actor=request.user, request_id=request_id)
        return Response(
            {
                "request_id": result["request_id"],
                "request_state": result["request_state"],
                "reserved_now": result["reserved_now"],
                "total_allocated": result["total_allocated"],
                "shortage": result["shortage"],
                "reservations": ReservationSummarySerializer(
                    result["reservations"], many=True
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class IssueReservationView(APIView):
    """POST /api/reservations/{id}/issue — officer issues unit with crossmatch_done=true."""

    permission_classes = [require_roles(ROLE_BANK_OFFICER)]

    def post(self, request, reservation_id: int):
        crossmatch_done = request.data.get("crossmatch_done")
        result = issue_reservation(
            actor=request.user,
            reservation_id=reservation_id,
            crossmatch_done=bool(crossmatch_done) if isinstance(crossmatch_done, bool) else False,
        )
        return Response(result, status=status.HTTP_200_OK)
