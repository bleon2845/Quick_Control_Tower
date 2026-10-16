# Quick Control Tower — Agent Guide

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
- `scripts/` — SQL migrations (numbered 001–060, run manually) + utility scripts.
- `tests/` — pytest for `services.*` modules. No conftest, no pytest config file.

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

- No conftest, no pytest config, no fixtures. Tests import `services.*` directly.
- Most tests are unit tests with inline `pd.DataFrame` fixtures.
- Some tests (e.g., `test_dashboard_snapshots.py`) need a real DB — check before running.
- No CI/CD config in the repo.

## Key gotchas

- SQL migration scripts in `scripts/` are **numbered sequentially but not auto-applied**. Run manually against the DB.
- No pre-commit, no Python formatter config. Code style is ad-hoc.
- `generate_refresh_token.py` at root is for Bigin OAuth token generation.
- The root `Dockerfile` builds the **scheduler** image; `api/Dockerfile` and `web/Dockerfile` are separate.
- Finance uploads and Excel parsing use `pandas`/`openpyxl`.
- BI Smart ETL expects `BI_SMART_SOURCE_SCHEMA` / `BI_SMART_SOURCE_TABLE` (and `_QUOTATIONS_*` variants) in `.env` — listed in `.env.example` but easy to miss.
