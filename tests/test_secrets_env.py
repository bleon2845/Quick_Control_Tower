"""Tests de resolución DATABASE_URL."""

from __future__ import annotations

from pathlib import Path

import pytest

from services import secrets_env


def test_get_database_url_uses_env_over_secrets_toml(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secrets_dir = tmp_path / "config"
    secrets_dir.mkdir()
    secrets_path = secrets_dir / "secrets.toml"
    secrets_path.write_text(
        'DATABASE_URL = "postgresql+psycopg2://u:p@host.example.com:5432/usa_operation"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg2://env:env@env.example.com:5432/qct",
    )
    monkeypatch.setattr(secrets_env, "_SECRETS_TOML_PATHS", (secrets_path,))
    url = secrets_env.get_database_url()
    assert url is not None
    assert "env.example.com" in url


def test_get_database_url_falls_back_to_secrets_toml(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secrets_dir = tmp_path / "config"
    secrets_dir.mkdir()
    secrets_path = secrets_dir / "secrets.toml"
    secrets_path.write_text(
        'DATABASE_URL = "postgresql+psycopg2://u:p@host.example.com:5432/usa_operation"\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(secrets_env, "_SECRETS_TOML_PATHS", (secrets_path,))
    url = secrets_env.get_database_url()
    assert url is not None
    assert "host.example.com" in url


def test_normalize_database_url_adds_ssl_for_rds() -> None:
    raw = "postgresql+psycopg2://u:longsecretpass@db.us-west-2.rds.amazonaws.com:5432/usa_operation"
    normalized = secrets_env.normalize_database_url(raw)
    assert "sslmode=require" in normalized
    from sqlalchemy.engine import make_url

    assert make_url(normalized).password == "longsecretpass"
