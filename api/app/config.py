"""Application configuration."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load project .env before reading settings (repo root = parent of api/)
_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")

from services.secrets_env import get_config_value, get_database_url  # noqa: E402

# Known placeholders / insecure defaults rejected at startup (QCT-2026-01).
_INSECURE_JWT_SECRETS = frozenset(
    {
        "change-me-in-production",
        "cambiar_secreto_jwt_largo_y_aleatorio",
        "dev-secret",
    }
)
_MIN_JWT_SECRET_LEN = 32


def _truthy(raw: str | None, *, default: bool = False) -> bool:
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes")


def require_jwt_secret(raw: str | None = None) -> str:
    """Return a strong JWT signing secret or raise before the API accepts traffic."""
    jwt = (raw if raw is not None else (
        get_config_value("QCT_JWT_SECRET") or get_config_value("JWT_SECRET") or ""
    )).strip()
    if not jwt:
        raise RuntimeError(
            "QCT_JWT_SECRET es obligatorio: define un secreto aleatorio fuerte en .env "
            "(p. ej. openssl rand -hex 32)."
        )
    if jwt in _INSECURE_JWT_SECRETS:
        raise RuntimeError(
            "QCT_JWT_SECRET usa un valor inseguro conocido (placeholder de ejemplo). "
            "Genera uno nuevo con: openssl rand -hex 32"
        )
    if len(jwt) < _MIN_JWT_SECRET_LEN:
        raise RuntimeError(
            f"QCT_JWT_SECRET es demasiado corto (mínimo {_MIN_JWT_SECRET_LEN} caracteres). "
            "Genera uno con: openssl rand -hex 32"
        )
    return jwt


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ROOT / ".env"), extra="ignore")

    app_name: str = "Quick Control Tower API"
    api_prefix: str = "/api"
    debug: bool = False

    database_url: str = ""
    jwt_secret: str  # required; no insecure default (QCT-2026-01)
    jwt_algorithm: str = "HS256"
    # Default 60 min (QCT-2026-22); override with QCT_ACCESS_TOKEN_EXPIRE_MINUTES.
    access_token_expire_minutes: int = 60
    pending_2fa_expire_minutes: int = 10

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # When True, allow http://LAN-IP:port origins (dev only). Never enable in production.
    cors_lan_dev: bool = False
    auth_disabled: bool = False
    auth_dev_show_code: bool = False

    # __Host- prefix when Secure (QCT-2026-20); plain name for local HTTP.
    cookie_name: str = "__Host-qct_access_token"
    cookie_secure: bool = True  # Secure by default (QCT-2026-08); opt out via QCT_COOKIE_INSECURE_DEV
    cookie_samesite: str = "lax"
    redis_url: str = ""
    kpi_cache_ttl_seconds: int = 300
    max_upload_bytes: int = 25 * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


def resolve_cookie_secure(
    *,
    insecure_dev: str | None = None,
    cookie_secure_raw: str | None = None,
) -> bool:
    """
    Secure cookies are on by default (QCT-2026-08).

    - ``QCT_COOKIE_INSECURE_DEV=true`` → Secure=False (local HTTP only)
    - else if ``QCT_COOKIE_SECURE`` is set → honor that value
    - else → True
    """
    if _truthy(insecure_dev if insecure_dev is not None else get_config_value("QCT_COOKIE_INSECURE_DEV")):
        return False
    raw = cookie_secure_raw if cookie_secure_raw is not None else get_config_value("QCT_COOKIE_SECURE")
    if raw is not None and str(raw).strip() != "":
        return _truthy(raw)
    return True


def resolve_cookie_name(*, cookie_secure: bool) -> str:
    """
    Prefer ``__Host-qct_access_token`` when Secure is on (QCT-2026-20).

    ``__Host-`` requires Secure, Path=/, and no Domain — all true for our cookie when
    Secure. Local HTTP (Secure=False) falls back to ``qct_access_token``.
    """
    override = (get_config_value("QCT_COOKIE_NAME") or "").strip()
    if override:
        return override
    if cookie_secure:
        return "__Host-qct_access_token"
    return "qct_access_token"


def _parse_access_token_expire_minutes(raw: str | None) -> int:
    try:
        minutes = int(raw) if raw is not None and str(raw).strip() else 60
    except (TypeError, ValueError):
        minutes = 60
    return max(5, min(minutes, 24 * 60))


@lru_cache
def get_settings() -> Settings:
    """Env vars + optional ``config/secrets.toml`` fallback."""
    db_url = get_database_url() or ""
    jwt = require_jwt_secret()
    cors = get_config_value("QCT_CORS_ORIGINS") or "http://localhost:3000,http://127.0.0.1:3000"
    redis_url = get_config_value("REDIS_URL") or get_config_value("QCT_REDIS_URL") or ""
    cookie_secure = resolve_cookie_secure()

    return Settings(
        database_url=db_url,
        jwt_secret=jwt,
        debug=_truthy(get_config_value("QCT_API_DEBUG")),
        access_token_expire_minutes=_parse_access_token_expire_minutes(
            get_config_value("QCT_ACCESS_TOKEN_EXPIRE_MINUTES")
        ),
        cors_origins=cors,
        cors_lan_dev=_truthy(get_config_value("QCT_CORS_LAN_DEV")),
        auth_disabled=_truthy(get_config_value("QCT_AUTH_DISABLED")),
        auth_dev_show_code=_truthy(get_config_value("QCT_AUTH_DEV_SHOW_CODE")),
        cookie_name=resolve_cookie_name(cookie_secure=cookie_secure),
        cookie_secure=cookie_secure,
        redis_url=redis_url,
        kpi_cache_ttl_seconds=int(get_config_value("QCT_KPI_CACHE_TTL") or 300),
        max_upload_bytes=_parse_max_upload_bytes(get_config_value("QCT_MAX_UPLOAD_MB")),
    )


def _parse_max_upload_bytes(raw: str | None) -> int:
    """QCT_MAX_UPLOAD_MB (default 25, clamped 1–100)."""
    try:
        mb = int(raw) if raw is not None and str(raw).strip() else 25
    except (TypeError, ValueError):
        mb = 25
    mb = max(1, min(mb, 100))
    return mb * 1024 * 1024


def warn_insecure_cookie_if_needed(settings: Settings | None = None) -> str | None:
    """
    Startup check (QCT-2026-08): warn when Secure cookies are off outside API debug.

    Returns the warning message when emitted, else None (handy for tests).
    """
    import logging

    cfg = settings or get_settings()
    if cfg.cookie_secure or cfg.debug:
        return None
    message = (
        "Session cookie Secure=False without QCT_API_DEBUG. "
        "Use QCT_COOKIE_INSECURE_DEV=true only for local HTTP; "
        "production must keep Secure cookies (default)."
    )
    logging.getLogger("qct.api.security").warning(message)
    return message


def auth_dev_show_code_enabled() -> bool:
    """True when 2FA code may be returned in API response (local dev only)."""
    return get_settings().auth_dev_show_code or _truthy(get_config_value("QCT_AUTH_DEV_SHOW_CODE"))
