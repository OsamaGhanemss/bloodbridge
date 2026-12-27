import { useAuth } from "../auth/AuthContext";

const DEMO_ROLES = [
  { role: "lab_technician", title: "Lab Technician", user: "tech1 — donations & screening" },
  { role: "bank_officer", title: "Bank Officer", user: "off1 — allocate, issue, dashboard" },
  { role: "hospital_staff", title: "Hospital Staff", user: "staff1 — ward requests" },
  { role: "admin", title: "Admin", user: "admin1 — read-only audit log" },
];

export default function SignInPage() {
  const { authMode, signInWithOidc, signInAsMockRole, error } = useAuth();

  return (
    <main className="signin-wrap">
      <div className="signin-grid">
        <section className="card">
          <div className="brand" style={{ marginBottom: "1rem" }}>
            <span className="brand-mark" aria-hidden="true">
              BB
            </span>
            <div>
              <h1 style={{ color: "#0f2942", fontSize: "1.4rem" }}>BloodBridge</h1>
              <span className="muted">
                University Hospital Blood Bank — Inventory &amp; Request System
              </span>
            </div>
          </div>

          <div className="banner banner-info" role="note">
            <strong>No password is entered here:</strong> sign-in is via hospital Single Sign-On
            (OpenID Connect).
          </div>

          {error && (
            <div className="banner banner-danger" role="alert">
              {error}
            </div>
          )}

          {authMode === "oidc" ? (
            <button type="button" className="btn btn-primary" onClick={signInWithOidc}>
              Sign in with hospital account
            </button>
          ) : (
            <>
              <p className="muted" style={{ marginTop: 0 }}>
                Local simulated OIDC provider is active. Select a hospital test role to sign in:
              </p>
              <div className="sso-grid">
                {DEMO_ROLES.map((item) => (
                  <button
                    key={item.role}
                    type="button"
                    className="sso-btn"
                    onClick={() => signInAsMockRole(item.role)}
                  >
                    <strong>{item.title}</strong>
                    <span>{item.user}</span>
                  </button>
                ))}
              </div>
            </>
          )}

          <p className="muted" style={{ marginTop: "1.15rem", marginBottom: 0 }}>
            All data in this system is invented. Patients appear only as reference numbers.
          </p>
        </section>

        <aside className="card" style={{ display: "flex", flexDirection: "column" }}>
          <h2 style={{ fontSize: "1.05rem", marginBottom: "0.2rem" }}>Safety &amp; Security Guarantees</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            Enforced server-side and at the database layer (PMP 5.7 &amp; PMP 12):
          </p>
          <ul className="safety-list">
            <li>
              <strong>Zero Passwords / OIDC SSO</strong>
              No password fields or database columns exist anywhere in BloodBridge.
            </li>
            <li>
              <strong>64-Pair Compatibility &amp; Row Locks</strong>
              Exhaustively verified red-cell table plus partial unique index preventing double reservation.
            </li>
            <li>
              <strong>Encrypted Donor Health Data</strong>
              Screening results and deferral dates stored as Fernet ciphertext at rest.
            </li>
            <li>
              <strong>External Crossmatch &amp; Audit Trail</strong>
              Every unit requires confirmed external crossmatch; immutable insert-only audit log.
            </li>
          </ul>
        </aside>
      </div>
    </main>
  );
}
