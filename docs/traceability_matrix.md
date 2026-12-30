# Traceability Matrix (Requirements → Design → Tests)

Updated against PMP 4.7 and PMP 16.5.

| Requirement | Priority | Design Element | Test Cases | Sprint | Status |
|---|---|---|---|---|---|
| FR-01 | M | `apps.accounts`, Keycloak/mock OIDC, `User` table (no password column) | T-08 | S1 | Implemented |
| FR-02 | M | `apps.donors` (eligibility service), `Donor` table | T-05 | S1 | Implemented |
| FR-03 | M | `apps.donations`, `Unit` table (42-day expiry, 56-day interval) | T-06 | S1 | Implemented |
| FR-04 | M | `apps.screening`, `ScreeningResult` (encrypted fields) | T-07, T-08, T-20 | S1 | Implemented |
| FR-05 | M | `apps.requests`, `BloodRequest`, `Notification` (emergency alert) | T-09 | S2 | Implemented |
| FR-06 | M | `apps.allocation`, `apps.core.compatibility`, partial unique index on `Reservation` | T-01, T-02, T-03, T-04 | S2 | Implemented |
| FR-07 | M | `apps.allocation.services.issue_reservation`, `Reservation`, `Notification` | T-10 | S2 | Implemented |
| FR-08 | M | `apps.jobs.services.run_lapse_and_expiry_job`, `Reservation` | T-11, T-25 | S3 | Implemented |
| FR-09 | M | `apps.jobs.services.run_lapse_and_expiry_job`, `Unit` | T-12, T-03 | S3 | Implemented |
| FR-10 | M | `apps.dashboard`, `StockLevel`, `GET /api/dashboard/stock` | T-13, T-19 | S3 | Implemented |
| FR-11 | S | `apps.requests.services.cancel_request` | T-14 | S2 | Implemented |
| FR-12 | S (reduced) | `apps.jobs.services.run_donor_reminders_job`, `Notification` log | T-15 | S3 | Implemented |
| FR-13 | S | `apps.donations.services.discard_unit` (Available) | T-16 | S3 | Implemented |
| FR-14 | S | Deferred (seeded `StockLevel` values displayed by FR-10) | — | Deferred | Deferred |
| FR-15 | C | Out of scope | — | Out of scope | Out of scope |
| FR-16 | S (Must-level) | `apps.audit`, insert-only `AuditEntry` | T-17 | S3 | Implemented |
| FR-17 | S | `apps.allocation.services.handle_damaged_reserved_unit`, `apps.donations` | T-16 | S3 | Implemented |
| FR-18 | M | `apps.donations.services.record_donation` (deferral check) | T-06, T-07 | S1 | Implemented |
| FR-19 | M | `apps.allocation.services.issue_reservation` (`crossmatch_done` required) | T-10 | S2 | Implemented |
| NFR-01 | Full | DB indexes, dashboard query, gunicorn workers | T-19 | S3 | Tested: p95 0.32 s |
| NFR-02 | Basic | Heartbeat alert, paper fallback documented in PMP 17 | T-26 | Pilot | Heartbeat built; T-26 not done |
| NFR-03 | Full | RBAC permission class on every endpoint, nginx TLS, no password column | T-08, T-18 | S1–S3 | Tested |
| NFR-04 | Full | OWASP checklist (PMP 12), security headers | T-18 | S3 | Tested: 0 high, 0 medium |
| NFR-05 | Full | Role checks, Fernet field encryption, patient ref only | T-08, T-20 | S1 | Implemented |
| NFR-06 | Basic | Semantic HTML, accessible labels/contrast/focus in React | T-24 | S3 | Tested: 0 axe violations |
| NFR-07 | Basic | Responsive CSS layout (>= 768 px) | T-24 | S3 | Tested: 0 axe violations |
| NFR-08 | Full | `pytest --cov-fail-under=70` in `pyproject.toml` and CI | CI report | S1–S3 | Implemented |
| NFR-09 | Basic | `ops/backup/backup.sh` and `restore.sh` (every 6 hours) | T-23 | S3 | Tested: all tables identical |
| NFR-10 | Full | `ops/docker-compose.yml` | T-22 | S3 | Tested; confirm with official images |
