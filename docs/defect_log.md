# Defect log

Severity follows PMP 11.4. D-01 to D-16 were found on 2026-12-30 while deploying and testing commit `55a7416`, D-17 the same day after the merge.
"Test" is the test that fails on the old code or the evidence file that shows the fix.

| ID | Sev. | Defect | Effect | Fix | Test |
|---|---|---|---|---|---|
| D-01 | 2 | Scheduler: cron started the job without the container's environment, so it opened SQLite instead of PostgreSQL | In Docker no reservation ever lapsed and no unit ever expired (FR-08, FR-09) | Environment saved at start and loaded by cron; jobs also run once at start | Live check: an overdue reservation and a day-42 unit handled by cron within 5 minutes |
| D-02 | 2 | First Keycloak sign-in of a seeded user hit the unique username and returned 500 | Nobody could sign in to the Docker deployment (FR-01); the screen showed no error | Seeded row is linked once to the Keycloak identity; an account already linked cannot be taken over; fixed user IDs in the realm | `test_d02_*` |
| D-03 | 1 | An overdue reservation could still be issued until the next job run (up to 5 minutes) | A unit past its 42-day expiry could be issued | Issue checks the reservation end and the unit expiry | `test_d03_*` |
| D-04 | 1 | `collected_at` could be in the future | The 56-day and deferral rules could be bypassed (FR-03, FR-18) | Future collection times rejected | `test_d04_*` |
| D-05 | 3 | Too long, non-text or `NaN` input reached the database | 500 instead of a clear message (PostgreSQL only; SQLite hid it) | Shared input checks, 400 with a message | `test_d05_*` |
| D-06 | 2 | A role changed in Keycloak was ignored after the first sign-in | A user kept old rights | Role taken from every token | `test_d06_*` |
| D-07 | 3 | Tokens issued to another client of the realm were accepted | Weak authentication (A07) | `azp` must be `bloodbridge-web` | `test_d07_*` |
| D-08 | 2 | The patient reference accepted a name | Patient names could be stored (NFR-05) | Reference needs a digit and no spaces | `test_d08_*` |
| D-09 | 2 | The audit log was insert-only in Python only, not in the database as PMP 5.7 says | Rows could be changed with SQL | PostgreSQL trigger rejects UPDATE and DELETE | `test_d09_*` |
| D-10 | 1 | `backup.sh` printed "Backup saved" when `pg_dump` failed; `restore.sh` went on after errors and into a full database | Silent loss of backups (NFR-09) | Dump written completely before it gets its name; restore is one transaction into an empty database | `evidence/T-23_backup_restore.txt` |
| D-11 | 2 | 54 published advisories in 5 pinned packages, while A06 was marked Verified | NFR-04 not met | Packages upgraded; `pip-audit` and `npm audit` added to CI | `evidence/dependency_scan.txt` |
| D-12 | 2 | The web app never used renewed Keycloak tokens (found by code review) | Calls would fail once the 5-minute token ended | Renewed tokens used; an ended session returns to sign-in with a message | 345 s session: 70 dashboard calls, all 200 |
| D-13 | 3 | Lists sent 200 to 300 rows although the screens show 40 to 100 | p95 was 2.0 s at 100 users, not under 2 s (NFR-01) | `limit` parameter; the screen says when a list is cut | `evidence/T-19_load_test.txt` |
| D-14 | 2 | The realm's `temporary` password flag has no effect on import; the app's CSP also blocked Keycloak's own scripts | Default passwords stayed valid | Password change forced at first sign-in; separate headers for Keycloak | Browser sign-in with all four roles |
| D-15 | 3 | CSP without `form-action`, API answers cacheable, nginx version shown, unknown paths answered 200 | Medium and low ZAP findings | nginx configuration tightened | `evidence/T-18_zap_report.html` |
| D-16 | 3 | Two tables not scrollable by keyboard at 768 px; last tab cut off; action results out of sight above long tables | NFR-06, NFR-07, OBJ-1 | Focusable tables, wrapping tabs, sticky result message | `evidence/T-24_accessibility.txt` |
| D-17 | 2 | nginx looked up the API's address only once, at start | After the API or Keycloak container was recreated, every call returned 502 until nginx restarted. Found by the first "Release evidence" run on GitHub | nginx asks Docker's DNS again every few seconds | Containers recreated with new addresses: 502 before, 200 after |

Closed: 17. Open severity 1 or 2: 0.

## Known limitations (open)

| ID | Sev. | Limitation | Workaround |
|---|---|---|---|
| K-1 | 3 | A unit held for a blood-group mismatch stays Collected; no screen resolves or discards it. The brief does not say what should happen next: ask the sponsor | Keep the bag in quarantine; officers see the discrepancy alert |
| K-2 | 3 | No "entered late" flag for entries re-keyed after an outage (PMP 10.4) | Note the time on the paper form and keep it |
| K-3 | 3 | Keycloak runs in development mode with its own small database inside the container; recreating the container resets the test passwords | Test realm only; the hospital's own identity provider replaces it |
| K-4 | 4 | The seed data marks units Available without screening records (3 samples have one) | Test data only |
| K-5 | 4 | Tested in Chrome only | Recorded deviation of NFR-07 |
