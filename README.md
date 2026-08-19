# Quick Control Tower

Enterprise web platform for operational, financial, and commercial analytics, data automation, and business intelligence.

## Main stack

- **Web:** Next.js (`web/`)
- **API:** FastAPI (`api/`)
- **ETL:** Python scheduler (`services/etl/scheduler/`)
- Python 3.11+
- PostgreSQL
- Pandas / SQLAlchemy

Arquitectura C4: **[docs/architecture/c4/README.md](docs/architecture/c4/README.md)**

## Enterprise platform (web + API)

```bash
# API + Web (recommended — opens API in a second terminal)
.\scripts\dev-enterprise.ps1
# or from web/: npm run dev:stack

# Or run separately:
# API (repo root)
pip install -r api/requirements.txt
uvicorn api.app.main:app --reload --port 8000

# Web
cd web && npm install && npm run dev
```

Verify API: http://localhost:8000/health → `{"status":"ok"}`

For local uvicorn (outside Docker), set `DATABASE_URL` to `localhost` (not `db`) in `.env`.

- Landing empresarial con **English / Spanish**
- Login con **2FA por email** (reutiliza `services/app_auth_store.py`)
- Roles **company** (interno) / **client** (portal KPIs por compañía)
- Audit log: tabla `app_login_log` + `GET /api/auth/login-log`

Docker: `docker compose up -d api web db redis mailpit scheduler`

| Servicio | Puerto | URL |
|----------|--------|-----|
| web | 3000 | http://localhost:3000 |
| api | 8000 | http://localhost:8000/api/docs |
| scheduler | — | ETL en background |

## Application modules (Next.js)

- Customer KPI — Inbound / Outbound
- Finances — Dashboard + Settings
- Commercial KPIs (Bigin)
- Rates EasyPost

## Quick start (development)

```bash
cp .env.example .env
# Edit .env (DATABASE_URL, API keys, etc.)

pip install -r requirements.txt
pip install -r api/requirements.txt
cd web && npm install
.\scripts\dev-enterprise.ps1
```

## Production deployment

See **[DEPLOY.md](DEPLOY.md)** for:

- Docker / `docker-compose` (api + web + scheduler + Postgres)
- Checklist of environment variables for IT
- Initial ETL commands

```bash
docker compose up -d --build
```

## Documentation

Índice completo: **[docs/README.md](docs/README.md)**

| Doc | Topic |
|-----|--------|
| [docs/getting-started/overview.md](docs/getting-started/overview.md) | Overview & business flow |
| [docs/architecture/overview.md](docs/architecture/overview.md) | Technical architecture |
| [docs/architecture/c4/README.md](docs/architecture/c4/README.md) | C4 model |
| [docs/reference/database-backend.md](docs/reference/database-backend.md) | Database |
| [docs/reference/platform-web-ui.md](docs/reference/platform-web-ui.md) | Next.js routes & modules |
| [docs/modules/](docs/modules/README.md) | Module guides (Inbound, Outbound, Finance, …) |

## Tests

```bash
pytest
cd web && npm run build
```
