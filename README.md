# Quick Control Tower

Enterprise web platform for operational, financial, and commercial analytics, data automation, and business intelligence.

## Main Stack
- Python
- Streamlit
- PostgreSQL
- Pandas
- SQLAlchemy

## Modules
- Home
- Status Operation

## Goal
Centralize business data, automate processing, and build executive dashboards with a scalable architecture.

## Configuration

Secrets are **not** stored in Python modules. Use either Streamlit’s local secrets file or process environment variables (recommended for servers, Task Scheduler, and CI).

1. Copy [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) to `.streamlit/secrets.toml` and fill in values. The real `secrets.toml` is gitignored.
2. For headless jobs, export the same variable names in the environment (no TOML file required).

| Name | Purpose |
| --- | --- |
| `BIGIN_CLIENT_ID` | Zoho Bigin OAuth client ID |
| `BIGIN_CLIENT_SECRET` | Zoho Bigin OAuth client secret |
| `BIGIN_REFRESH_TOKEN` | OAuth refresh token for Bigin |
| `BIGIN_BASE_URL` | Optional; defaults to `https://www.zohoapis.com/bigin/v2` |
| `DATABASE_URL` | Optional; PostgreSQL URL for future ETL / dashboards (e.g. `postgresql+psycopg2://...`) |
| `EASYPOST_API_KEY` | EasyPost API key (rates flows) |
| `BIGIN_OAUTH_CODE` | One-time authorization code; use only with `generate_refresh_token.py` (environment only) |

In `secrets.toml` you may group Bigin keys under `[bigin]` as `client_id`, `client_secret`, `refresh_token`, and optional `base_url`; the loader accepts that shape or flat `BIGIN_*` keys at the root of the file.

If Bigin credentials were ever committed to git, rotate them in the Zoho API Console and update your local secrets only.

In code, read the optional database URL with `from services.secrets_env import get_database_url`.