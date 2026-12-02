"""La protección de PostgreSQL rechaza RDS y no deja pasar .env."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg2
import pytest

from tests.postgres_guard import assert_local_test_database


def test_postgres_connect_is_blocked_by_default() -> None:
    with pytest.raises(psycopg2.OperationalError, match="bloqueado"):
        psycopg2.connect(os.environ["DATABASE_URL"])


def test_rds_host_is_rejected() -> None:
    with pytest.raises(pytest.UsageError, match="rds.amazonaws.com"):
        assert_local_test_database(
            "postgresql+psycopg2://user:secret@mydb.abc123.us-east-1.rds.amazonaws.com:5432/prod"
        )


def test_local_hosts_are_allowed() -> None:
    for url in (
        "postgresql+psycopg2://qct:qct@localhost:5432/qct_test",
        "postgresql+psycopg2://qct:qct@127.0.0.1:5433/qct_test",
        "postgresql+psycopg2://qct:qct@db:5432/qct_test",
    ):
        assert assert_local_test_database(url) in {"localhost", "127.0.0.1", "db"}


def test_local_database_without_test_suffix_is_rejected() -> None:
    """Las pruebas vacían la base: una base local de desarrollo no se acepta."""
    for url in (
        "postgresql+psycopg2://qct:qct@127.0.0.1:5432/qct",
        "postgresql+psycopg2://qct:qct@localhost:5432/qct_test_backup",
        "postgresql+psycopg2://qct:qct@localhost:5432/",
    ):
        with pytest.raises(pytest.UsageError, match="_test"):
            assert_local_test_database(url)


def test_missing_database_fails_when_integration_is_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.postgres_guard import missing_test_database

    monkeypatch.setenv("QCT_REQUIRE_INTEGRATION", "1")
    with pytest.raises(pytest.fail.Exception, match="QCT_REQUIRE_INTEGRATION"):
        missing_test_database("sin base")

    monkeypatch.delenv("QCT_REQUIRE_INTEGRATION")
    with pytest.raises(pytest.skip.Exception):
        missing_test_database("sin base")


def test_env_file_cannot_restore_database_url_or_cookie_flag(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            (
                "DATABASE_URL=postgresql+psycopg2://user:secret@prod.abc.us-east-1.rds.amazonaws.com:5432/prod",
                "QCT_COOKIE_INSECURE_DEV=true",
                "QCT_COOKIE_SECURE=false",
            )
        ),
        encoding="utf-8",
    )
    import dotenv

    dotenv.load_dotenv(env_file, override=True)
    assert "rds.amazonaws.com" not in os.environ["DATABASE_URL"]
    assert "QCT_COOKIE_INSECURE_DEV" not in os.environ
    assert "QCT_COOKIE_SECURE" not in os.environ


def test_unit_database_url_stays_on_the_blocked_local_port() -> None:
    assert os.environ["DATABASE_URL"].endswith("@127.0.0.1:1/blocked")
