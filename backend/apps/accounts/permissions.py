"""Explicit RBAC permission classes for every endpoint (NFR-03, PMP 5.9)."""

import logging

from rest_framework.permissions import BasePermission

logger = logging.getLogger("bloodbridge.security")


class IsAuthenticatedUser(BasePermission):
    """Requires a valid bearer token identifying an active BloodBridge user."""

    def has_permission(self, request, view) -> bool:
        return bool(request.user and getattr(request.user, "is_authenticated", False))


def require_roles(*allowed_roles: str) -> type[BasePermission]:
    """Return a DRF permission class permitting only users with one of ``allowed_roles``."""
    allowed_set = frozenset(allowed_roles)

    class RolePermission(BasePermission):
        message = "You do not have permission to perform this action."

        def has_permission(self, request, view) -> bool:
            user = request.user
            if not user or not getattr(user, "is_authenticated", False):
                return False
            if user.role in allowed_set:
                return True
            logger.warning(
                "Unauthorized access denied: user=%s role=%s path=%s method=%s",
                user.username,
                user.role,
                request.path,
                request.method,
            )
            return False

    RolePermission.__name__ = f"RequireRoles_{'_'.join(sorted(allowed_set))}"
    return RolePermission
