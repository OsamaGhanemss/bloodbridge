# BloodBridge — Blood Bank Inventory and Hospital Request System

SE440 Software Project Management Capstone (`CSP_22`, JUST).  
Implements the MVP defined in **PMP 0–16 (Sprints 1–3)**: donor registration & eligibility, donations, encrypted screening results, ward requests, compatible red-cell allocation with 24-hour reservations and concurrency safety, crossmatch-confirmed issue, cancellation, scheduled lapse/expiry/reminder jobs, inventory dashboard, read-only audit log, RBAC via OIDC (Keycloak or mock SSO fallback with **zero password columns**), Docker Compose deployment, backups, and CI pipeline.

> **Important:** All data in this project is invented. Patients appear only as reference numbers (`P-xxxxx`). The system supports the crossmatch and clinical judgment; it never replaces them.

## Architecture

- **Backend (`backend/`)**: Python 3.13 + Django 5.2 + Django REST Framework modular monolith (`accounts`, `audit`, `notifications`, `donors`, `donations`, `screening`, `requests`, `allocation`, `jobs`, `dashboard`, `core`).
  - PostgreSQL 16 in Docker/CI; SQLite (WAL mode) fallback for local development without Docker.
  - All business rules live in service layers (`services.py`), backed by database constraints including a partial unique index `UNIQUE(unit_id) WHERE status = 'ACTIVE'` on `Reservation`.
  - Field-level authenticated symmetric encryption (Fernet) at rest for `ScreeningResult` and `Donor.deferred_until`.
  - Injectable UTC clock (`bloodbridge.clock`) for deterministic testing of 24-hour lapse, 42-day expiry, and 56-day donation/reminder rules.
- **Frontend (`frontend/`)**: React 18 + Vite single-page app implementing all 6 wireframes of PMP 5.11, responsive from 768 px up, accessible (WCAG 2.1 AA).
- **Operations (`ops/`)**: Docker Compose (`postgres`, `keycloak`, `api`, `scheduler`, `nginx`, `backup`), Keycloak realm export, TLS nginx config with HTTP→HTTPS redirect and security headers, 6-hour `pg_dump` backup & restore scripts.
- **CI (`.github/workflows/ci.yml`)**: Ruff lint, `pytest` with real PostgreSQL 16 and ≥70% coverage gate, React production build, Docker Compose validation.

## Quickstart (Local Development, No Docker)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_data
.\.venv\Scripts\python.exe manage.py runserver 8000
```
Default local mode uses SQLite (`backend/db.sqlite3`) and `AUTH_MODE=mock` (hospital SSO simulation with no passwords).

Seeded accounts (`seed_data`, deterministic `random.Random(42)`):
- `tech1` — `lab_technician`
- `off1` — `bank_officer`
- `staff1` — `hospital_staff` (`Ward A`)
- `admin1` — `admin`

Seeded dataset matches PMP 16.2: **2,000 donors**, **600 units** across all 8 groups, **300 requests**, and 8 `StockLevel` minimum rows.

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 (proxies `/api` to `http://127.0.0.1:8000`).

### 3. Running Tests, Coverage & Lint
```powershell
cd backend
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\pytest.exe --cov=apps --cov-report=term-missing --cov-fail-under=70
```

## One-Command Deployment (Docker Compose)

Needs Docker and a shell (Git Bash on Windows).

```bash
sh ops/deploy.sh          # sign-in through Keycloak: https://localhost
sh ops/deploy.sh --demo   # role buttons instead of Keycloak, for demos and load tests
```

The script creates `ops/.env` with random secrets and a self-signed certificate on the first run, starts everything
and runs `ops/smoke_test.sh`. The browser warns about the self-signed certificate; accept it for local use.

Keycloak test users: `tech1`, `off1`, `staff1`, `admin1`. The first password is `change-me-` plus the user name, and
Keycloak asks for a new one at once.

- Start again with fresh data: `docker compose -f ops/docker-compose.yml down -v`, then deploy
- Test backup and restore (T-23): `sh ops/test_backup_restore.sh`
- Public demo on Render's free plan: `render.yaml` (New > Blueprint)
- Evidence on official images: GitHub > Actions > **Release evidence** > Run workflow

## Scheduled Jobs
Run manually at any time:
```powershell
cd backend
.\.venv\Scripts\python.exe manage.py run_scheduled_jobs
```
In Docker Compose, the `scheduler` container runs this every 5 minutes via cron and updates the `JobHeartbeat` table monitored by the dashboard.

## Documentation
- [Red-cell compatibility table sign-off](docs/compatibility_table_signoff.md)
- [Traceability matrix (FR/NFR → Design → Tests)](docs/traceability_matrix.md)
- [Test report](docs/test_report.md) and [evidence](docs/evidence)
- [Defect log](docs/defect_log.md), [change log](docs/change_log.md), [OWASP checklist](docs/owasp_checklist.md)
- Forms to fill in: [status report](docs/templates/status_report.md), [T-21](docs/templates/T-21_usability_test.md), [T-26](docs/templates/T-26_uptime_and_paper.md)
