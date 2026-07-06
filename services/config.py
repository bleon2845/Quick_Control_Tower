"""Configuración Mintsoft WMS (BASE_URL, API_KEY). Lectura perezosa vía env o secrets.toml."""

from __future__ import annotations

import os

from dotenv import load_dotenv

from services.secrets_env import get_config_value

load_dotenv()


def get_base_url() -> str:
    raw = get_config_value("BASE_URL") or os.getenv("BASE_URL", "")
    return str(raw).strip().rstrip("/")


def get_api_key() -> str:
    return (get_config_value("API_KEY") or os.getenv("API_KEY", "") or "").strip()


def require_mintsoft_config() -> tuple[str, str]:
    """Exige credenciales Mintsoft; usar antes de llamadas API en modo live."""
    base = get_base_url()
    key = get_api_key()
    if not base:
        raise ValueError(
            "BASE_URL no está configurado. Defínalo en .env, variables de entorno "
            "o `.env` / `config/secrets.toml` (ver DEPLOY.md)."
        )
    if not key:
        raise ValueError(
            "API_KEY no está configurado. Defínalo en .env, variables de entorno "
            "o `.env` / `config/secrets.toml` (ver DEPLOY.md)."
        )
    return base, key


def __getattr__(name: str):
    if name == "BASE_URL":
        return get_base_url()
    if name == "API_KEY":
        return get_api_key()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
