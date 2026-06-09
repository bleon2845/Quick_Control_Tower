"""Tests de resolución DATABASE_URL."""

from __future__ import annotations

from pathlib import Path

import pytest

from services import secrets_env


def test_get_database_url_prefers_secrets_toml_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secrets_dir = tmp_path / ".streamlit"
    secrets_dir.mkdir()
    (secrets_dir / "secrets.toml").write_text(
        'DATABASE_URL = "postgresql+psycopg2://u:p@host.example.com:5432/usa_operation"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg2://wrong:wrong@wrong.example.com:5432/bi_smart",
    )
    monkeypatch.setattr(secrets_env, "_SECRETS_TOML_PATH", secrets_dir / "secrets.toml")
    monkeypatch.setattr(secrets_env, "_streamlit_secrets_root", lambda: None)
    url = secrets_env.get_database_url()
    assert url is not None
    assert "host.example.com" in url
    assert url.endswith("/usa_operation") or "usa_operation" in url


def test_normalize_database_url_adds_ssl_for_rds() -> None:
    raw = "postgresql+psycopg2://u:longsecretpass@db.us-west-2.rds.amazonaws.com:5432/usa_operation"
    normalized = secrets_env.normalize_database_url(raw)
    assert "sslmode=require" in normalized
    from sqlalchemy.engine import make_url

    assert make_url(normalized).password == "longsecretpass"
