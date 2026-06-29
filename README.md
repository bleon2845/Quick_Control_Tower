# Quick Control Tower

Enterprise web platform for operational, financial, and commercial analytics, data automation, and business intelligence.

## Main stack

- **Enterprise web:** Next.js (`web/`) + FastAPI (`api/`)
- **Legacy UI:** Streamlit (migración gradual de `screens/`)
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

Docker: `docker compose up -d api web db mailpit`

| Servicio | Puerto | URL |
|----------|--------|-----|
| web | 3000 | http://localhost:3000 |
| api | 8000 | http://localhost:8000/api/docs |
| Streamlit (legacy) | 8501 | http://localhost:8501 |

## Application pages

- Home
- Commercial KPIs (Bigin)
- Inbound / Outbound client KPIs (Mintsoft)
- Rates EasyPost
- Inventory (pistoleo)

## Quick start (development)

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
cp .env.example .env
# Edit secrets.toml and .env

# Local only — skip login form:
streamlit run Home.py
```

La app queda en **http://localhost:8501** (el navegador debería abrirse solo). Acceso **sin login** por defecto (`QCT_AUTH_DISABLED=true` en `.env.example`).

## Production deployment

See **[DEPLOY.md](DEPLOY.md)** for:

- Docker / `docker-compose` (app + scheduler + optional Postgres)
- Checklist of environment variables for IT
- Initial ETL commands
- Public URL access (`QCT_AUTH_DISABLED=true` by default; optional app login)

```bash
docker compose up -d --build
```

Healthcheck: `python scripts/healthcheck.py`

## Configuration

Secrets are **not** stored in Python modules. Use environment variables (recommended for Docker/IT) or `.streamlit/secrets.toml` locally.

| Name | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL (KPIs PG, Rates, Inventory online, ETL) |
| `BASE_URL` | Mintsoft WMS API base URL |
| `API_KEY` | Mintsoft `ms-apikey` |
| `EASYPOST_API_KEY` | EasyPost rates |
| `BIGIN_CLIENT_ID` / `SECRET` / `REFRESH_TOKEN` | Zoho Bigin OAuth |
| `BIGIN_BASE_URL` | Optional Bigin API host |
| `QCT_AUTH_DISABLED` | `true` = acceso abierto con la URL (default producción) |
| `QCT_AUTH_USERNAME` / `QCT_AUTH_PASSWORD` | Solo si `QCT_AUTH_DISABLED=false` |
| `QCT_AUTH_USERS` | Opcional multi-usuario si login activado |

Full list and networking notes: **DEPLOY.md** and `docs/06-apis-externas-y-config.md`.

Technical documentation: **`docs/README.md`**.
