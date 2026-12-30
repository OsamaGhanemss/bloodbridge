# OWASP Top 10 (2021) checklist, PMP 12.5

Checked 2026-12-30. "Done" means that the control was tested, not only written.

| ID | Category | Control | Evidence | Done |
|---|---|---|---|---|
| A01 | Broken access control | Role list on every endpoint; ownership check on cancel | T-08: every route in `urls.py`, 4 roles and no token (the test fails if a route is missing) | ☑ |
| A02 | Cryptographic failures | HTTPS with redirect and HSTS; screening results and deferral dates encrypted; keys outside the repository | T-20, T-22 smoke test | ☑ |
| A03 | Injection | ORM parameters, input checks, React escaping, CSP without inline code | T-18 tests, ZAP active scan | ☑ |
| A04 | Insecure design | Rules in the service layer and the database; one active reservation per unit by unique index | T-01 to T-04, T-19 integrity check | ☑ |
| A05 | Security misconfiguration | Debug off; start refused without secrets, or with demo sign-in unless it is allowed; forced password change; headers | T-22, ZAP | ☑ |
| A06 | Vulnerable components | Pinned versions; `pip-audit` and `npm audit` in CI | `evidence/dependency_scan.txt` | ☑ |
| A07 | Authentication failures | OpenID Connect with PKCE; 5-minute tokens; signature, issuer and client checked; no passwords stored | T-08, `test_d02`, `test_d06`, `test_d07` | ☑ |
| A08 | Integrity failures | Forward-only migrations; table hash in `/api/version`. **Branch protection on `main` still has to be switched on** | CI | ☐ |
| A09 | Logging and monitoring | Insert-only audit log (database trigger); refused access logged; stale-job warning. Uptime monitor follows with T-26 | T-13, T-17, `test_d09` | ☑ |
| A10 | Server-side request forgery | The API calls only the configured Keycloak address | Code review | ☑ |

| Role | Name | Signature | Date |
|---|---|---|---|
| Security lead | Laith Al Ali | | |
| Quality lead | Osama Ghanem | | |
