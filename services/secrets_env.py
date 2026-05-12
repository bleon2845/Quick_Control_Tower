"""Resolve secrets from process environment or Streamlit ``secrets.toml``."""

from __future__ import annotations

import os
from typing import Any

__all__ = [
    "get_config_value",
    "require_config",
    "get_database_url",
]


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


def get_database_url() -> str | None:
    """PostgreSQL URL for ETL jobs and read-only dashboard queries (optional until wired)."""
    return get_config_value("DATABASE_URL")
