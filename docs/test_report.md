# BloodBridge Test Report — Evidence Summary

Compiled from local verification runs on Windows (Python 3.13.7, Node v24.15.0, SQLite WAL fallback; PostgreSQL 16 + gunicorn configured in `ops/docker-compose.yml` and `.github/workflows/ci.yml`).

## Automated Test Suite (`pytest`)
- Command: `.\.venv\Scripts\pytest.exe --cov=apps --cov-report=term-missing --cov-fail-under=70`
- Result: **35 passed, 0 failed** (`8.49s`)
- Statement coverage: **92.06%** (gate: `>= 70%`, **PASS**)
- Static analysis (`ruff check .`): **All checks passed (0 errors)**

| Test Suite | PMP Test IDs | Coverage Highlights | Result |
|---|---|---|---|
| `test_t01_t03_compatibility_allocation.py` | T-01, T-02, T-03 | All 64 donor×patient pairs vs signed table & independent antigen oracle (27/37); allocation priority order; 23 h / 24 h / 24 h 1 min exclusion | PASS |
| `test_t04_concurrency.py` | T-04 | Partial unique index SQL rejection + 10 rounds × 20 concurrent threads with zero double reservations | PASS |
| `test_t05_t07_donors_screening.py` | T-05, T-06, T-07 | Age 17/18/65/66, weight 49/50, 55/56-day interval, FR-18 deferral boundary, all 4 reactive markers (12-mo deferral), group mismatch alert | PASS |
| `test_t08_rbac_auth.py` | T-08 | Every endpoint × 4 roles + unauthenticated; zero `password` columns anywhere in DB schema; mock token rejects `password` | PASS |
| `test_t09_t10_t14_requests_issue_cancel.py` | T-09, T-10, T-14 | Request 0/1/6/7 units, emergency alert, mandatory external crossmatch confirmation, cancellation ownership & release | PASS |
| `test_t11_t12_t15_t25_jobs.py` | T-11, T-12, T-15, T-25 | Controllable clock 23 h 59 m vs 24 h lapse, Day 41 vs Day 42 expiry, deduplicated FR-12 reminders, accelerated 24 h simulation | PASS |
| `test_t13_t16_t17_t20_dashboard_discard_audit_crypto.py` | T-13, T-16, T-17, T-20 | Dashboard reconciliation & stale heartbeat, FR-13/FR-17 discard & replacement, insert-only audit unit lifecycle trace, raw SQL Fernet ciphertext verification | PASS |
| `test_t18_security_owasp.py` | T-18 | SQL injection inputs, expired/tampered/malformed JWTs, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), read-only audit HTTP `405`, privacy key-leak check, full CRUD API flow | PASS |

## Frontend Build
- Command: `npm run build` in `frontend/`
- Result: **PASS** (`38 modules transformed`, production bundle built in `583 ms`, `0` errors)

## NFR-01 Latency Benchmark (`backend/scripts/benchmark_nfr01.py`)
Measured against local single-process Django dev server (`runserver` + SQLite) on the seeded 2,000 donors / 600 units / 300 requests dataset:

| Concurrency | Requests | Errors | p50 | p95 | p99 | vs `< 2000 ms p95` |
|---|---|---|---|---|---|---|
| 25 workers | 100 | 0 | 294.7 ms | 734.4 ms | 984.5 ms | **PASS** |
| 100 workers | 200 | 9 | 1177.3 ms | 3129.8 ms | 3245.0 ms | CHECK (dev single-process SQLite limit) |

> **Pilot note:** Production/CI runs **gunicorn (4 workers) + PostgreSQL 16** (`backend/Dockerfile`, `ops/docker-compose.yml`). Run `locust -f backend/tests/locustfile.py` against the deployed Docker stack to confirm formal `T-19` compliance at 100 concurrent users.

## Not Verified Locally
Docker / `psql` are not installed on this workstation, so `ops/docker-compose.yml`, Keycloak OIDC (`AUTH_MODE=oidc`), PostgreSQL 16 row locking, `ops/backup/backup.sh`, and an automated OWASP ZAP scan remain to be executed on a Docker-enabled host or GitHub Actions CI.
