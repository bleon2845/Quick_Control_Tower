"""Resolve secrets from process environment or optional ``secrets.toml``."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from sqlalchemy.engine import make_url

__all__ = [
    "get_config_value",
    "require_config",
    "get_database_url",
    "describe_database_url",
    "normalize_database_url",
]

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_SECRETS_TOML_PATHS: tuple[Path, ...] = (
    _PROJECT_ROOT / "config" / "secrets.toml",
)


def _trim(val: str | None) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _load_secrets_toml() -> dict[str, Any] | None:
    for path in _SECRETS_TOML_PATHS:
        if not path.is_file():
            continue
        try:
            import tomllib

            with path.open("rb") as handle:
                data = tomllib.load(handle)
            return dict(data) if isinstance(data, dict) else None
        except Exception:
            continue
    return None


def _nested(root: dict[str, Any], section: str, key: str) -> str | None:
    if section not in root:
        return None
    sec = root[section]
    if not isinstance(sec, dict):
        return None
    return _trim(sec.get(key))


def get_config_value(
    env_key: str,
    *,
    default: str | None = None,
    toml_section_key: tuple[str, str] | None = None,
) -> str | None:
    """Prefer ``os.environ[env_key]``, then optional ``secrets.toml``, then ``[section].key``."""
    v = _trim(os.environ.get(env_key))
    if v is not None:
        return v
    secrets_dict = _load_secrets_toml()
    if secrets_dict is None:
        return default
    v = _trim(secrets_dict.get(env_key))
    if v is not None:
        return v
    if toml_section_key:
        sec, inner = toml_section_key
        v = _nested(secrets_dict, sec, inner)
        if v is not None:
            return v
    return default


def require_config(
    env_key: str,
    *,
    toml_section_key: tuple[str, str] | None = None,
) -> str:
    val = get_config_value(env_key, default=None, toml_section_key=toml_section_key)
    if val is None:
        raise RuntimeError(
            f"Missing required configuration: {env_key}. "
            "Set it in the environment or in `.env` / `config/secrets.toml`."
        )
    return val


def get_database_url() -> str | None:
    """
    PostgreSQL URL del proyecto.

    Prioridad: ``DATABASE_URL`` en entorno, luego ``secrets.toml`` opcional.
    """
    fallback = get_config_value("DATABASE_URL")
    if fallback:
        return normalize_database_url(fallback)
    return None


def normalize_database_url(url: str) -> str:
    """Añade ``sslmode=require`` en hosts RDS AWS cuando falta."""
    try:
        parsed = make_url(url)
    except Exception:
        return url
    host = (parsed.host or "").lower()
    query = dict(parsed.query) if parsed.query else {}
    if "amazonaws.com" in host and "sslmode" not in query:
        parsed = parsed.update_query_dict({"sslmode": "require"})
        return parsed.render_as_string(hide_password=False)
    return url


def describe_database_url(url: str | None = None) -> str:
    """Safe label ``user@host:port/database`` for error messages."""
    resolved = url or get_database_url()
    if not resolved:
        return "(DATABASE_URL not configured)"
    try:
        parsed = make_url(resolved)
    except Exception:
        return "(invalid DATABASE_URL)"
    user = parsed.username or "?"
    host = parsed.host or "?"
    port = parsed.port or "?"
    db = parsed.database or "?"
    return f"base={db!r} · {user}@{host}:{port}"
