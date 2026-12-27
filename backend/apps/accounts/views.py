"""Auth endpoints: GET /api/me and mock OIDC token issuer (dev/test only, zero passwords)."""

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import issue_mock_token
from apps.accounts.models import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_BANK_OFFICER,
    ROLE_HOSPITAL_STAFF,
    ROLE_LAB_TECHNICIAN,
    User,
)
from apps.accounts.permissions import require_roles
from apps.accounts.serializers import UserSerializer

MOCK_USERS = {
    ROLE_LAB_TECHNICIAN: {
        "oidc_sub": "mock-sub-tech1",
        "username": "tech1",
        "name": "Lina Haddad",
        "email": "tech1@bloodbridge.local",
        "role": ROLE_LAB_TECHNICIAN,
        "ward": "",
    },
    ROLE_BANK_OFFICER: {
        "oidc_sub": "mock-sub-off1",
        "username": "off1",
        "name": "Omar Mansour",
        "email": "off1@bloodbridge.local",
        "role": ROLE_BANK_OFFICER,
        "ward": "",
    },
    ROLE_HOSPITAL_STAFF: {
        "oidc_sub": "mock-sub-staff1",
        "username": "staff1",
        "name": "Dr. Rami Khalil",
        "email": "staff1@bloodbridge.local",
        "role": ROLE_HOSPITAL_STAFF,
        "ward": "Ward A",
    },
    ROLE_ADMIN: {
        "oidc_sub": "mock-sub-admin1",
        "username": "admin1",
        "name": "Nour Al-Zoubi",
        "email": "admin1@bloodbridge.local",
        "role": ROLE_ADMIN,
        "ward": "",
    },
}


class MeView(APIView):
    """GET /api/me — current authenticated user and role (FR-01)."""

    permission_classes = [require_roles(*ALL_ROLES)]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class MockTokenView(APIView):
    """POST /api/auth/mock-token — simulated hospital SSO sign-in (AUTH_MODE=mock only)."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def post(self, request):
        if settings.AUTH_MODE != "mock":
            return Response(
                {"error": "Mock SSO endpoint is disabled in OIDC mode."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if "password" in request.data:
            return Response(
                {"error": "Passwords are not accepted. Use hospital SSO."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        username = request.data.get("username")
        role = request.data.get("role")

        user = None
        if username:
            user = User.objects.filter(username=username, is_active=True).first()
            if user is None:
                for spec in MOCK_USERS.values():
                    if spec["username"] == username:
                        user, _ = User.objects.get_or_create(
                            oidc_sub=spec["oidc_sub"], defaults=spec
                        )
                        break
        elif role in MOCK_USERS:
            spec = MOCK_USERS[role]
            user = User.objects.filter(username=spec["username"], is_active=True).first()
            if user is None:
                user, _ = User.objects.get_or_create(oidc_sub=spec["oidc_sub"], defaults=spec)

        if user is None:
            return Response(
                {"error": "Provide a valid demo username or role."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        token = issue_mock_token(user)
        return Response(
            {
                "access_token": token,
                "token_type": "Bearer",
                "user": UserSerializer(user).data,
            }
        )
