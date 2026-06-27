"""Application configuration."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load project .env before reading settings (repo root = parent of api/)
_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")

from services.secrets_env import get_config_value, get_database_url  # noqa: E402


def _truthy(raw: str | None, *, default: bool = False) -> bool:
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ROOT / ".env"), extra="ignore")

    app_name: str = "Quick Control Tower API"
    api_prefix: str = "/api"
    debug: bool = False

    database_url: str = ""
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    pending_2fa_expire_minutes: int = 10

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    auth_disabled: bool = False
    auth_dev_show_code: bool = False

    cookie_name: str = "qct_access_token"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    redis_url: str = ""
    kpi_cache_ttl_seconds: int = 300

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Env vars + ``.streamlit/secrets.toml`` (same resolution as Streamlit app)."""
    db_url = get_database_url() or ""
    jwt = (
        get_config_value("QCT_JWT_SECRET")
        or get_config_value("JWT_SECRET")
        or "change-me-in-production"
    )
    cors = get_config_value("QCT_CORS_ORIGINS") or "http://localhost:3000,http://127.0.0.1:3000"
    redis_url = get_config_value("REDIS_URL") or get_config_value("QCT_REDIS_URL") or ""

    return Settings(
        database_url=db_url,
        jwt_secret=jwt,
        debug=_truthy(get_config_value("QCT_API_DEBUG")),
        cors_origins=cors,
        auth_disabled=_truthy(get_config_value("QCT_AUTH_DISABLED")),
        auth_dev_show_code=_truthy(get_config_value("QCT_AUTH_DEV_SHOW_CODE")),
        cookie_secure=_truthy(get_config_value("QCT_COOKIE_SECURE")),
        redis_url=redis_url,
        kpi_cache_ttl_seconds=int(get_config_value("QCT_KPI_CACHE_TTL") or 300),
    )


def auth_dev_show_code_enabled() -> bool:
    """True when 2FA code may be returned in API response (local dev only)."""
    return get_settings().auth_dev_show_code or _truthy(get_config_value("QCT_AUTH_DEV_SHOW_CODE"))
