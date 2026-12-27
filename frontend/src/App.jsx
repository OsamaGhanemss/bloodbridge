import { useCallback, useEffect, useMemo, useState } from "react";
import { apiRequest } from "./api/client";
import { useAuth } from "./auth/AuthContext";
import AuditLogPage from "./pages/AuditLogPage";
import DashboardPage from "./pages/DashboardPage";
import DonorDonationPage from "./pages/DonorDonationPage";
import RequestsAllocationPage from "./pages/RequestsAllocationPage";
import ScreeningPage from "./pages/ScreeningPage";
import SignInPage from "./pages/SignInPage";
import UnitsPage from "./pages/UnitsPage";

const TABS = [
  { id: "dashboard", label: "Inventory Dashboard", roles: ["lab_technician", "bank_officer"] },
  { id: "units", label: "Units Inventory", roles: ["lab_technician", "bank_officer"] },
  { id: "donors", label: "Donors & Donations", roles: ["lab_technician", "bank_officer"] },
  { id: "screening", label: "Screening", roles: ["lab_technician", "bank_officer"] },
  { id: "requests", label: "Requests & Allocation", roles: ["hospital_staff", "bank_officer"] },
  { id: "audit", label: "Audit Log", roles: ["admin"] },
];

export default function App() {
  const { user, loading, signOut } = useAuth();
  const [versionInfo, setVersionInfo] = useState(null);
  const [unreadCount, setUnreadCount] = useState(0);

  const visibleTabs = useMemo(
    () => (user ? TABS.filter((t) => t.roles.includes(user.role)) : []),
    [user]
  );

  const [activeTab, setActiveTab] = useState("");

  // Reset active tab immediately when user logs out or switches accounts
  useEffect(() => {
    setActiveTab("");
  }, [user?.id]);

  // Derive effectiveTab synchronously during render to prevent transient 403 fetches on role switch
  const effectiveTab = visibleTabs.some((t) => t.id === activeTab)
    ? activeTab
    : visibleTabs[0]?.id || "";

  const handleUnreadUpdate = useCallback((count) => {
    setUnreadCount(count);
  }, []);

  useEffect(() => {
    if (!user) {
      setUnreadCount(0);
      return;
    }
    apiRequest("/api/version")
      .then(setVersionInfo)
      .catch(() => setVersionInfo(null));
    apiRequest("/api/notifications")
      .then((list) => setUnreadCount(list.filter((n) => !n.is_read).length))
      .catch(() => setUnreadCount(0));
  }, [user]);

  if (loading) {
    return (
      <main className="signin-wrap">
        <div className="card">Loading BloodBridge…</div>
      </main>
    );
  }

  if (!user) {
    return <SignInPage />;
  }

  const canSeeRequests = user.role === "bank_officer" || user.role === "hospital_staff";

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            BB
          </span>
          <div>
            <h1>BloodBridge</h1>
            <span className="brand-sub">University Hospital Blood Bank</span>
          </div>
        </div>
        <div className="header-meta">
          {unreadCount > 0 && canSeeRequests && (
            <button
              type="button"
              className="unread-pill"
              onClick={() => setActiveTab("requests")}
              title="View unread notifications"
            >
              {unreadCount} alert{unreadCount === 1 ? "" : "s"}
            </button>
          )}
          <span>{user.name}</span>
          <span className="role-badge">{user.role.replace("_", " ")}</span>
          <button
            type="button"
            className="btn btn-light btn-sm"
            onClick={() => {
              setActiveTab("");
              signOut();
            }}
          >
            Sign out
          </button>
        </div>
      </header>

      <nav className="nav-bar" aria-label="Primary navigation">
        {visibleTabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`nav-tab ${effectiveTab === tab.id ? "active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      <main className="main-content">
        {effectiveTab === "dashboard" && (
          <DashboardPage onNotificationsUpdated={handleUnreadUpdate} />
        )}
        {effectiveTab === "units" && <UnitsPage />}
        {effectiveTab === "donors" && <DonorDonationPage />}
        {effectiveTab === "screening" && <ScreeningPage />}
        {effectiveTab === "requests" && (
          <RequestsAllocationPage onNotificationsUpdated={handleUnreadUpdate} />
        )}
        {effectiveTab === "audit" && <AuditLogPage />}
      </main>

      <footer className="app-footer">
        <span>
          Invented test data only · Patients referenced by number only · Crossmatch performed
          outside the system
        </span>
        {versionInfo && (
          <span className="tabular">
            v{versionInfo.version} · rules v{versionInfo.rule_params_version} · compat #
            {versionInfo.compatibility_table_hash}
          </span>
        )}
      </footer>
    </div>
  );
}
