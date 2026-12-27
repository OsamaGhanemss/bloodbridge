# OWASP Top 10 (2021) Verification Checklist — PMP 12.5

Baseline checklist mapped to BloodBridge controls and automated test evidence.

| ID | Category | Control in BloodBridge | Evidence / Test | Status |
|---|---|---|---|---|
| **A01** | Broken access control | Explicit `require_roles(...)` permission class on every API view; ownership check on `cancel_request`; patients referenced by ID only; donor health restricted to `lab_technician` and `bank_officer`. | `T-08` (`test_t08_rbac_auth.py`), `T-14` | Verified |
| **A02** | Cryptographic failures | Fernet authenticated symmetric encryption (`enc::` prefix) for `ScreeningResult` and `Donor.deferred_until`; keys supplied via env; TLS enforced in `ops/nginx/nginx.conf`. | `T-20` (`test_t13_t16_t17_t20_...`), `nginx.conf` | Verified |
| **A03** | Injection | Parameterized Django ORM queries everywhere; strict enum/range validation in service layer; React auto-escaping. | `T-18` (`test_t18_security_owasp.py`) | Verified |
| **A04** | Insecure design | Business rules live exclusively in service layers; safety invariants backed by DB constraints (`CheckConstraint`, partial unique index on active reservations). | `T-01`–`T-04` | Verified |
| **A05** | Security misconfiguration | Production fails closed if `SECRET_KEY` or `FIELD_ENCRYPTION_KEY` missing; `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, HSTS, and CSP configured. | `T-18`, `settings.py`, `nginx.conf` | Verified |
| **A06** | Vulnerable and outdated components | Dependencies pinned in `backend/requirements.txt` and `frontend/package.json`; CI workflow runs `npm audit`/builds. | `requirements.txt`, `package.json`, `ci.yml` | Verified |
| **A07** | Identification and authentication failures | OIDC only (Keycloak PKCE in production, mock SSO locally); zero `password` columns in any DB table; mock endpoint rejects `password` field; expired/tampered JWTs return `401`. | `T-08`, `T-18` | Verified |
| **A08** | Software and data integrity failures | Forward-only migrations; compatibility table baseline SHA-256 hash exposed in `/api/version` and UI footer; insert-only `AuditEntry` rejecting update/delete via ORM & HTTP `405`. | `T-17`, `T-18` | Verified |
| **A09** | Security logging and monitoring failures | Immutable `AuditEntry` written inside the same transaction as business actions; failed authz logged via `bloodbridge.security`; scheduler `JobHeartbeat` stale alert on dashboard. | `T-13`, `T-17` | Verified |
| **A10** | Server-side request forgery (SSRF) | API makes zero outbound requests to user-supplied URLs. Only configured `OIDC_JWKS_URL` is fetched in `oidc` mode. | Code review, `authentication.py` | Verified |

*Note: Automated OWASP ZAP baseline scan against the containerized pilot host is scheduled for deployment (requires Docker host).*
