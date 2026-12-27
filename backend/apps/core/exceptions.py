"""Domain exceptions and DRF exception handler translating rules to standard HTTP codes."""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class BloodBridgeError(Exception):
    """Base domain error."""

    http_status = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str, code: str = "rule_violation") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class RuleViolationError(BloodBridgeError):
    """Raised when a domain or safety rule rejects an operation (HTTP 400)."""

    http_status = status.HTTP_400_BAD_REQUEST


class ConflictError(BloodBridgeError):
    """Raised on concurrent reservation or state conflict (HTTP 409)."""

    http_status = status.HTTP_409_CONFLICT


class ForbiddenError(BloodBridgeError):
    """Raised when an authenticated user lacks permission/ownership (HTTP 403)."""

    http_status = status.HTTP_403_FORBIDDEN


def custom_exception_handler(exc, context):
    if isinstance(exc, BloodBridgeError):
        return Response(
            {"error": exc.message, "code": exc.code},
            status=exc.http_status,
        )
    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and "detail" in response.data:
        response.data = {"error": str(response.data["detail"])}
    return response
