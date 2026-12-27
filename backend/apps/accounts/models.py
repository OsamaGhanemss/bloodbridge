"""User model with NO password column (FR-01, NFR-03)."""

from django.db import models

ROLE_LAB_TECHNICIAN = "lab_technician"
ROLE_BANK_OFFICER = "bank_officer"
ROLE_HOSPITAL_STAFF = "hospital_staff"
ROLE_ADMIN = "admin"

ROLE_CHOICES = [
    (ROLE_LAB_TECHNICIAN, "Lab Technician"),
    (ROLE_BANK_OFFICER, "Bank Officer"),
    (ROLE_HOSPITAL_STAFF, "Hospital Staff"),
    (ROLE_ADMIN, "Admin"),
]

ALL_ROLES = (
    ROLE_LAB_TECHNICIAN,
    ROLE_BANK_OFFICER,
    ROLE_HOSPITAL_STAFF,
    ROLE_ADMIN,
)


class User(models.Model):
    """Identity synced from OIDC provider (Keycloak or mock test realm). No passwords stored."""

    oidc_sub = models.CharField(max_length=255, unique=True)
    username = models.CharField(max_length=150, unique=True)
    name = models.CharField(max_length=200)
    email = models.EmailField()
    role = models.CharField(max_length=32, choices=ROLE_CHOICES)
    ward = models.CharField(max_length=100, blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "bb_user"
        ordering = ["username"]

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
