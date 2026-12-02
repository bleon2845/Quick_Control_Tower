"""migrate.py contra PostgreSQL local (QCT_TEST_DATABASE_URL)."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT_112 = _ROOT / "scripts" / "112_ops_schema_migration.sql"

pytestmark = pytest.mark.integration


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_integration", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _point_migrate_at(
    migrate: object,
    monkeypatch: pytest.MonkeyPatch,
    folder: Path,
    *,
    host: str = "127.0.0.1",
) -> None:
    from qct.core.db.engine import get_engine, reset_engine_cache

    monkeypatch.setattr(migrate, "_SCRIPTS", folder)
    monkeypatch.setattr(migrate, "database_host", lambda url=None: host)
    monkeypatch.setattr(migrate, "get_engine", lambda process="migrator": get_engine(process=process))
    reset_engine_cache()


def test_status_when_registry_missing(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _load_migrate()
    shutil.copy(_SCRIPT_112, tmp_path / _SCRIPT_112.name)
    _point_migrate_at(migrate, monkeypatch, tmp_path)

    assert migrate.main(["--status"]) == 0
    output = capsys.readouterr().out
    assert "La tabla ops.schema_migration no existe." in output
    assert "pendiente" in output


def test_apply_confirm_host_second_run_and_checksum(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _load_migrate()
    shutil.copy(_SCRIPT_112, tmp_path / _SCRIPT_112.name)
    _point_migrate_at(migrate, monkeypatch, tmp_path)

    assert migrate.main(["--apply", "--confirm-host", "127.0.0.1"]) == 0
    first_out = capsys.readouterr().out
    assert f"112 {_SCRIPT_112.name} aplicada" in first_out
    assert "Aplicadas: 1." in first_out

    with fresh_db.connect() as connection:
        count_after_first = connection.execute(
            text("SELECT COUNT(*) FROM ops.schema_migration")
        ).scalar_one()
    assert count_after_first == 1

    assert migrate.main(["--apply", "--confirm-host", "127.0.0.1"]) == 0
    second_out = capsys.readouterr().out
    assert "No había migraciones pendientes." in second_out
    with fresh_db.connect() as connection:
        count_after_second = connection.execute(
            text("SELECT COUNT(*) FROM ops.schema_migration")
        ).scalar_one()
    assert count_after_second == 1

    with fresh_db.begin() as connection:
        connection.execute(
            text("UPDATE ops.schema_migration SET checksum = 'altered-for-test'")
        )

    assert migrate.main(["--apply", "--confirm-host", "127.0.0.1"]) == 1
    err = capsys.readouterr().err
    assert "checksum distinto" in err
    assert "No se aplica nada." in err


def test_like_percent_sql_runs_through_migrate_literal(fresh_db: Engine) -> None:
    """Fase 0: LIKE '%x%' llega entero a PostgreSQL (no es parámetro)."""
    migrate = _load_migrate()
    with fresh_db.begin() as connection:
        # Si % se interpretara como bind, exec_driver_sql fallaría.
        migrate.execute_literal(connection, "SELECT 'ab' LIKE '%x%' AS matched")
        row = connection.exec_driver_sql(
            "SELECT 'xyx' LIKE '%x%' AS matched",
            execution_options={"no_parameters": True},
        ).one()
    assert row[0] is True
