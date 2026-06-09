"""Resolve secrets from process environment or Streamlit ``secrets.toml``."""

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

_SECRETS_TOML_PATH = Path(__file__).resolve().parents[1] / ".streamlit" / "secrets.toml"


def _trim(val: str | None) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _streamlit_secrets_root() -> dict[str, Any] | None:
    try:
        from streamlit.runtime.secrets import secrets_singleton

        if not secrets_singleton.load_if_toml_exists():
            return None
        raw = secrets_singleton.to_dict()
        return dict(raw) if raw is not None else None
    except Exception:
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
    """Prefer ``os.environ[env_key]``, then the same key in ``secrets.toml``, then ``[section].key``."""
    v = _trim(os.environ.get(env_key))
    if v is not None:
        return v
    secrets_dict = _streamlit_secrets_root()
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
            "Set it in the environment or in .streamlit/secrets.toml "
            "(see .streamlit/secrets.toml.example)."
        )
    return val


def _database_url_from_secrets_file() -> str | None:
    """Lee ``DATABASE_URL`` directamente de ``.streamlit/secrets.toml``."""
    if not _SECRETS_TOML_PATH.is_file():
        return None
    try:
        import tomllib

        with _SECRETS_TOML_PATH.open("rb") as handle:
            data = tomllib.load(handle)
    except Exception:
        return None
    raw = data.get("DATABASE_URL")
    return _trim(str(raw)) if raw is not None else None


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


def get_database_url() -> str | None:
    """
    PostgreSQL URL del proyecto.

    Prioridad:
    1. ``DATABASE_URL`` en ``.streamlit/secrets.toml`` (archivo local)
    2. Variable de entorno / secrets de Streamlit en runtime
    """
    from_file = _database_url_from_secrets_file()
    if from_file:
        return normalize_database_url(from_file)

    fallback = get_config_value("DATABASE_URL")
    if fallback:
        return normalize_database_url(fallback)
    return None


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
