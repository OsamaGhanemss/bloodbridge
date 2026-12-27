# BloodBridge — Blood Bank Inventory and Hospital Request System

SE440 Software Project Management Capstone (`CSP_22`, JUST).  
Implements the MVP defined in **PMP 0–16 (Sprints 1–3)**: donor registration & eligibility, donations, encrypted screening results, ward requests, compatible red-cell allocation with 24-hour reservations and concurrency safety, crossmatch-confirmed issue, cancellation, scheduled lapse/expiry/reminder jobs, inventory dashboard, read-only audit log, RBAC via OIDC (Keycloak or mock SSO fallback with **zero password columns**), Docker Compose deployment, backups, and CI pipeline.

> **Important:** All data in this project is invented. Patients appear only as reference numbers (`P-xxxxx`). The system supports the crossmatch and clinical judgment; it never replaces them.

## Architecture

- **Backend (`backend/`)**: Python 3.13 + Django 5.1 + Django REST Framework modular monolith (`accounts`, `audit`, `notifications`, `donors`, `donations`, `screening`, `requests`, `allocation`, `jobs`, `dashboard`, `core`).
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

```bash
cp ops/.env.example ops/.env
# Set strong POSTGRES_PASSWORD, SECRET_KEY, FIELD_ENCRYPTION_KEY, and Keycloak admin password in ops/.env
bash ops/nginx/generate-self-signed-cert.sh
docker compose -f ops/docker-compose.yml up --build -d
```

For production/pilot, replace the self-signed certificate with a CA-issued TLS certificate and set `DJANGO_DEBUG=0` and `AUTH_MODE=oidc`.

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
