"""Configuración: entorno, luego `.env`, luego `config/secrets.toml`."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_ENV_PATH = _ROOT / ".env"
_SECRETS_PATH = _ROOT / "config" / "secrets.toml"


def _trim(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raw_text = path.read_text(encoding="cp1252")
    values: dict[str, str] = {}
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _read_secrets() -> dict[str, object]:
    if not _SECRETS_PATH.is_file():
        return {}
    try:
        with _SECRETS_PATH.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def get_config_value(key: str, *, default: str | None = None) -> str | None:
    """Lee `key` del entorno, después de `.env` y al final de `secrets.toml`."""
    from_env = _trim(os.environ.get(key))
    if from_env is not None:
        return from_env
    from_file = _trim(_parse_env_file(_ENV_PATH).get(key))
    if from_file is not None:
        return from_file
    secrets = _read_secrets()
    from_toml = _trim(secrets.get(key))
    if from_toml is not None:
        return from_toml
    return default


def get_database_url() -> str | None:
    """URL de PostgreSQL, si está configurada."""
    return get_config_value("DATABASE_URL")
