# Quick Control Tower — Agent Guide

## Target architecture (mandatory)

- **Before creating or migrating any module, table, job, agent or feature, read and follow [`docs/architecture/target-architecture.md`](docs/architecture/target-architecture.md).**
- Architecture: modular monolith, hexagonal modules, light CQRS, queues and Outbox. It is not MVC.
- New backend code goes in `qct/modules/<module>/`; new frontend code goes in `web/src/features/<module>/`. `api/` and `services/` are legacy under migration: only small fixes there.
- Any exception requires an ADR in `docs/architecture/adr/`.

## Current system

The directory map and the commands in this file describe the system that runs today (`api/`, `services/`, and `uvicorn api.app.main:app`). For new code, [`docs/architecture/target-architecture.md`](docs/architecture/target-architecture.md) prevails.

## Stack

| Layer | Dir | Tech |
|-------|-----|------|
| Web | `web/` | Next.js 15, TypeScript, Tailwind, React Query, ECharts |
| API | `api/` | FastAPI, uvicorn, JWT, Redis cache |
| Services | `services/` | Shared Python: auth, ETL, finance analytics |
| ETL Scheduler | `services/etl/scheduler/scheduler.py` | APScheduler (separate container) |
| Infra | `compose.yml`, `compose.dev.yml` | Docker Compose (PostgreSQL, Redis, Mailpit) |

## Directory ownership

- `web/` — Next.js app. Entry: `web/src/app/layout.tsx`. Platform routes under `web/src/app/platform/`.
- `api/` — FastAPI app. Entry: `api/app/main.py`. Uses `sys.path` hack to import from root `services/`.
- `services/` — Shared Python. Auth (`app_auth_store.py`), DB (`database.py`), secrets (`secrets_env.py`), ETL sync jobs, analytics modules.
- `services/etl/` — ETL pipelines. Each `sync_*.py` has its own `run_sync()` entry.
- `utils/` — Small helpers used by the web app (`formatters.py`).
- `scripts/` — SQL migrations (numbered sequentially; check the latest number before creating one; run manually) + utility scripts.
- `tests/` — pytest for `services.*` and `qct.*`. `tests/conftest.py` isolates tests from production PostgreSQL.

## Dev commands

```bash
# Setup
pip install -r requirements.txt && pip install -r api/requirements.txt
cd web && npm install
cp .env.example .env   # edit secrets, DATABASE_URL, API keys

# Run (Windows helper)
.\scripts\dev-enterprise.ps1

# Or separately (from repo root):
uvicorn api.app.main:app --reload --port 8000
cd web && npm run dev                           # port 3000

# Docker
docker compose -f compose.dev.yml -f compose.yml up -d
# Makefile shortcuts: make up, make restart

# Tests
pytest                    # all tests (no config needed)
pytest tests/test_file.py # single file
pytest -x                 # stop on first failure

# Web lint / build
cd web && npm run lint
cd web && npm run build
```

## Architecture notes

- **API imports services via `sys.path` hack**: `api/app/main.py:8-10` inserts repo root into `sys.path`. All `from services.*` imports work because of this.
- **Dev proxy**: Next.js rewrites `/qct-api/*` → FastAPI (see `web/next.config.js:19-26`). In dev, use `http://localhost:3000/qct-api/...` to avoid CORS. The backend URL is read from `API_BACKEND_URL` then `NEXT_PUBLIC_API_URL`.
- **No auth in dev**: Set `QCT_AUTH_DISABLED=true` in `.env`. 2FA codes go to Mailpit (SMTP_HOST=mailpit inside Docker, localhost outside).
- **Secrets fallback**: `services/secrets_env.py` checks env vars, then `.env`, then optional `config/secrets.toml`.
- **DB connection**: `services/database.py` has lazy engine init. Auto-adds `sslmode=require` for AWS RDS hosts.
- **ETL runs separately**: The scheduler container runs `python -m services.etl.scheduler.scheduler`. Never run ETL inside the API process in production.
- **ETL schedule**: see `docs/modules/ETLScheduler.md` (server UTC). QBO P&L 06:00, Primus 06:15, QuickApp 06:20, Bigin deals 06:30/10:00/18:30/23:30 UTC (not on mintsoft orders :00). APScheduler runs on **local server time**.
- **Docker build arg for web**: `NEXT_PUBLIC_API_URL` is baked in at build time (see `web/Dockerfile`). Compose reads it from the host `.env` and passes it as a build arg.
- **Deploy notes**: see `DEPLOY.md` (production setup, HTTPS, `QCT_COOKIE_SECURE`).

## AI automations

- **Before touching `services/automations/`, its API routers, or its panel section in `web/`, read and follow [`docs/modules/Automations.md`](docs/modules/Automations.md).** It defines the stack, architecture, business/safety rules and working process for the AI automations layer.
- Key constraints: reuse the existing scheduler + Redis worker (no Celery), SQL scripts in `scripts/` (no Alembic), Next.js panel in `web/` (no separate app). AI only extracts/classifies; code does all calculations; low-confidence cases go to human review.

## Testing quirks

- Production uses Python 3.11. Do not treat another local interpreter as the production runtime.
- The local `.env` points at AWS RDS. No test may connect to that database.
- `tests/conftest.py` loads before the application. It discards `DATABASE_URL` from `.env` and from the shell, blocks every PostgreSQL connection, and ignores local flags such as `QCT_COOKIE_INSECURE_DEV` and `QCT_COOKIE_SECURE`.
- Unit tests are the default. They cannot open PostgreSQL; a connection raises a clear error.

```powershell
pytest -q
# or explicitly:
python -m pytest -q -m "not integration"
```

- Integration tests carry the `integration` marker. They connect only through `QCT_TEST_DATABASE_URL`, and only when the host is `localhost`, `127.0.0.1`, or `db`. Any other host stops the run. The database name must end in `_test` (for example `qct_test`), because the fixtures drop every schema before each test; a local dev database such as `qct` is rejected. If the variable is missing, those tests are **skipped** locally (they do not use another database); with `QCT_REQUIRE_INTEGRATION=1`, as in CI, they **fail** instead.
- Local disposable DB: `compose.test.yml` service `db-test` on **127.0.0.1:5433** (avoids whatever already listens on 5432). Image `postgres:16-alpine` — same major as `docs/architecture/c4/02-containers.md`. **IT must confirm the major version of production RDS.**
- Helper (does not read `.env`; tears down `db-test` even if pytest fails):

```powershell
.\scripts\test-db.ps1 test
# also: .\scripts\test-db.ps1 up | down
```

- Manual equivalent:

```powershell
docker compose -f compose.test.yml up -d
$env:QCT_TEST_DATABASE_URL = "postgresql+psycopg2://qct:qct@127.0.0.1:5433/qct_test"
python -m pytest -q -m integration
docker compose -f compose.test.yml down
```

- Most tests are unit tests with inline `pd.DataFrame` fixtures. Tests import `services.*` directly.
- A test that needs a real database must be marked `integration` and must use a local `QCT_TEST_DATABASE_URL`.

## CI

- Two independent pipelines with the same checks:
  - GitHub: `.github/workflows/ci.yml` (Actions on `origin`)
  - Gitea: `.gitea/workflows/ci.yml` (Actions on `smartquick`)
- Runs on push to `main`, pull requests targeting `main`, and manual `workflow_dispatch`.
- Checks:
  - Python 3.11 unit tests (`pytest -m "not integration"`) — no database.
  - Python 3.11 integration job with a `postgres:16-alpine` service (`qct` / `qct` / `qct_test`) and `QCT_TEST_DATABASE_URL` to `127.0.0.1:5432` — runs `pytest -m integration`.
  - Next.js 20 lint + production build.
- No secrets, no `.env`, no RDS, and no deploy. Unit job does not set `DATABASE_URL` / `QCT_TEST_DATABASE_URL`. `NEXT_PUBLIC_API_URL` is a fictitious build-time value.
- Gitea: enable **Repository Actions** in the repo settings and keep an `act_runner` registered with label `ubuntu-latest`. The Gitea workflow uses absolute `https://github.com/actions/...` URLs so action downloads do not depend on `DEFAULT_ACTIONS_URL=self`.

## Key gotchas

- SQL migration scripts in `scripts/` are **numbered sequentially but not auto-applied**. Run manually against the DB.
- No pre-commit, no Python formatter config. Code style is ad-hoc.
- `generate_refresh_token.py` at root is for Bigin OAuth token generation.
- The root `Dockerfile` builds the **scheduler** image; `api/Dockerfile` and `web/Dockerfile` are separate.
- Finance uploads and Excel parsing use `pandas`/`openpyxl`.
- BI Smart ETL expects `BI_SMART_SOURCE_SCHEMA` / `BI_SMART_SOURCE_TABLE` (and `_QUOTATIONS_*` variants) in `.env` — listed in `.env.example` but easy to miss.
