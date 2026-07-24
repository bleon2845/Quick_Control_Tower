# Quick Control Tower — Agent Guide

## Stack

| Layer | Dir | Tech |
|-------|-----|------|
| Web | `web/` | Next.js 15, TypeScript, Tailwind, React Query, ECharts |
| API | `api/` | FastAPI, uvicorn, JWT, Redis cache |
| Services | `services/` | Shared Python: auth, ETL, finance analytics |
| ETL Scheduler | `services/etl/scheduler/` | APScheduler (separate container) |
| Infra | `compose.yml`, `compose.dev.yml` | Docker Compose (PostgreSQL, Redis, Mailpit) |

## Directory ownership

- `web/` — Next.js app. Entry: `web/src/app/layout.tsx`. Platform routes under `web/src/app/platform/`.
- `api/` — FastAPI app. Entry: `api/app/main.py`. Uses `sys.path` hack to import from root `services/`.
- `services/` — Shared Python. Auth (`app_auth_store.py`), DB (`database.py`), secrets (`secrets_env.py`), ETL sync jobs, analytics modules.
- `services/etl/` — ETL pipelines. Each sync module has its own `run_sync()` entry.
- `scripts/` — SQL migrations (numbered 001–058, run manually) + utility scripts.
- `tests/` — pytest for `services.*` modules. No conftest, no pytest config file.

## Dev commands

```bash
# Setup
pip install -r requirements.txt && pip install -r api/requirements.txt
cd web && npm install

# Run
cp .env.example .env   # edit DATABASE_URL, API keys
.\scripts\dev-enterprise.ps1   # Windows; starts API + web

# Or separately:
uvicorn api.app.main:app --reload --port 8000   # from repo root
cd web && npm run dev                           # port 3000

# Docker
docker compose -f compose.dev.yml -f compose.yml up -d

# Tests
pytest                    # all tests (no config needed)
pytest tests/test_file.py # single file

# Web lint (no formatter found)
cd web && npm run lint

# Web build check
cd web && npm run build
```

## Architecture notes

- **API imports services via `sys.path` hack**: `api/app/main.py:8-10` inserts repo root into `sys.path`. All `from services.*` imports work because of this.
- **Dev proxy**: Next.js rewrites `/qct-api/*` → FastAPI (see `web/next.config.js:19-26`). In dev, use `http://localhost:3000/qct-api/...` to avoid CORS.
- **No auth in dev**: Set `QCT_AUTH_DISABLED=true` in `.env`.
- **Secrets fallback**: `services/secrets_env.py` checks env vars, then `.env`, then optional `config/secrets.toml`.
- **DB connection**: `services/database.py` has lazy engine init. Auto-adds `sslmode=require` for AWS RDS hosts.
- **ETL runs separately**: The scheduler container runs `python -m services.etl.scheduler.scheduler`. Never run ETL inside the API process in production.
- **ETL schedule**: Bigin deals every 15min, activities every 15min (offset 5min), Mintsoft ASN every 30min, Mintsoft orders hourly, clients daily at 00:00, BI Smart services daily at 05:00, EasyPost Sundays 00:00.

## Testing quirks

- No conftest, no pytest config, no fixtures. Tests import `services.*` directly.
- Most tests are unit tests with inline `pd.DataFrame` fixtures.
- Some tests (e.g., `test_dashboard_snapshots.py`) likely need a real DB — check before running.
- Run `pytest -x` to stop on first failure.

## Key gotchas

- SQL migration scripts in `scripts/` are **numbered sequentially** but **not auto-applied**. Run manually against the DB.
- No pre-commit, no formatter config found. Code style is ad-hoc.
- No CI/CD config found in the repo.
- `generate_refresh_token.py` at root is for Bigin OAuth token generation.
- The root `Dockerfile` builds **scheduler** image; `api/Dockerfile` and `web/Dockerfile` are separate.
- Finance uploads and Excel parsing use `pandas`/`openpyxl`.
- APScheduler runs on **local server time** (cron expressions).
