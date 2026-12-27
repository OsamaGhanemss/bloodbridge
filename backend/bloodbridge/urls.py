"""Root URL routing for BloodBridge API (PMP 5.9)."""

from django.urls import path

from apps.accounts.views import MeView, MockTokenView
from apps.allocation.views import AllocateRequestView, IssueReservationView
from apps.audit.views import AuditLogListView
from apps.core.views import CompatibilityTableView, HealthView, VersionView
from apps.dashboard.views import DashboardStockView
from apps.donations.views import DiscardUnitView, RecordDonationView, UnitListView
from apps.donors.views import DonorDetailView, DonorListCreateView
from apps.notifications.views import (
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
)
from apps.requests.views import CancelRequestView, RequestListCreateView
from apps.screening.views import RecordScreeningView

urlpatterns = [
    # Health, version & compatibility reference
    path("api/health", HealthView.as_view(), name="api-health"),
    path("api/version", VersionView.as_view(), name="api-version"),
    path("api/compatibility", CompatibilityTableView.as_view(), name="api-compatibility"),
    # Auth (FR-01)
    path("api/auth/mock-token", MockTokenView.as_view(), name="api-mock-token"),
    path("api/me", MeView.as_view(), name="api-me"),
    # Donors (FR-02)
    path("api/donors", DonorListCreateView.as_view(), name="api-donors"),
    path("api/donors/<int:donor_id>", DonorDetailView.as_view(), name="api-donor-detail"),
    # Donations & Units (FR-03, FR-10, FR-13, FR-17, FR-18)
    path(
        "api/donors/<int:donor_id>/donations",
        RecordDonationView.as_view(),
        name="api-donor-donations",
    ),
    path("api/units", UnitListView.as_view(), name="api-units"),
    path("api/units/<int:unit_id>/discard", DiscardUnitView.as_view(), name="api-unit-discard"),
    # Screening (FR-04)
    path(
        "api/units/<int:unit_id>/screening",
        RecordScreeningView.as_view(),
        name="api-unit-screening",
    ),
    # Requests & Allocation (FR-05, FR-06, FR-07, FR-11, FR-19)
    path("api/requests", RequestListCreateView.as_view(), name="api-requests"),
    path(
        "api/requests/<int:request_id>/allocate",
        AllocateRequestView.as_view(),
        name="api-request-allocate",
    ),
    path(
        "api/requests/<int:request_id>/cancel",
        CancelRequestView.as_view(),
        name="api-request-cancel",
    ),
    path(
        "api/reservations/<int:reservation_id>/issue",
        IssueReservationView.as_view(),
        name="api-reservation-issue",
    ),
    # Dashboard (FR-10)
    path("api/dashboard/stock", DashboardStockView.as_view(), name="api-dashboard-stock"),
    # Notifications (FR-05, FR-07, FR-08)
    path("api/notifications", NotificationListView.as_view(), name="api-notifications"),
    path(
        "api/notifications/read-all",
        NotificationMarkAllReadView.as_view(),
        name="api-notifications-read-all",
    ),
    path(
        "api/notifications/<int:notification_id>/read",
        NotificationMarkReadView.as_view(),
        name="api-notification-read",
    ),
    # Audit log (FR-16)
    path("api/audit", AuditLogListView.as_view(), name="api-audit"),
]
