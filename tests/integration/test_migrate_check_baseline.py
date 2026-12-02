"""--check y --baseline contra PostgreSQL local."""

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
_SCRIPT_117 = _ROOT / "scripts" / "117_ops_schema_migration_filename_pk.sql"

pytestmark = pytest.mark.integration


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_check_baseline", path)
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


def test_check_on_empty_database_lists_missing_and_writes_nothing(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _load_migrate()
    (tmp_path / "112_ops_schema_migration.sql").write_text(
        "CREATE SCHEMA IF NOT EXISTS ops;\n"
        "CREATE TABLE IF NOT EXISTS ops.schema_migration (\n"
        "  number INTEGER NOT NULL,\n"
        "  filename TEXT PRIMARY KEY,\n"
        "  checksum TEXT NOT NULL,\n"
        "  applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n"
        "  applied_by TEXT NOT NULL DEFAULT CURRENT_USER\n"
        ");\n",
        encoding="utf-8",
    )
    (tmp_path / "113_probe.sql").write_text(
        "CREATE TABLE IF NOT EXISTS public.check_probe_table (id INT);\n",
        encoding="utf-8",
    )
    _point_migrate_at(migrate, monkeypatch, tmp_path)

    public_tables_sql = text(
        """
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
        """
    )
    with fresh_db.connect() as connection:
        before = {str(name) for name in connection.execute(public_tables_sql).scalars()}

    assert migrate.main(["--check", "--confirm-host", "127.0.0.1"]) == 0
    output = capsys.readouterr().out
    assert "No se escribió nada." in output
    assert "no revisa columnas agregadas con ALTER" in output
    assert "check_probe_table" in output
    assert "Faltan:" in output
    assert "registro ausente" in output or "pendientes" in output

    with fresh_db.connect() as connection:
        after = {str(name) for name in connection.execute(public_tables_sql).scalars()}
    assert after == before
    assert "check_probe_table" not in after


def test_baseline_registers_without_running_sql(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _load_migrate()
    shutil.copy(_SCRIPT_112, tmp_path / _SCRIPT_112.name)
    shutil.copy(_SCRIPT_117, tmp_path / _SCRIPT_117.name)
    poison = tmp_path / "001_should_not_create.sql"
    poison.write_text(
        "CREATE TABLE IF NOT EXISTS public.baseline_poison (id INT);\n",
        encoding="utf-8",
    )
    twin = tmp_path / "001_other_historical.sql"
    twin.write_text("-- solo comentario histórico\nSELECT 1;\n", encoding="utf-8")
    _point_migrate_at(migrate, monkeypatch, tmp_path)

    assert migrate.main(["--apply", "--confirm-host", "127.0.0.1"]) == 0
    apply_out = capsys.readouterr().out
    assert "aplicada" in apply_out
    assert migrate.main(["--baseline", "--confirm-host", "127.0.0.1"]) == 0
    out1 = capsys.readouterr().out
    assert "001_should_not_create.sql baseline" in out1

    with fresh_db.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM ops.schema_migration")).scalar_one()
        poison_exists = connection.execute(
            text("SELECT to_regclass('public.baseline_poison')")
        ).scalar_one()
        rows = {
            row[0]: row[1]
            for row in connection.execute(
                text(
                    "SELECT filename, applied_by FROM ops.schema_migration "
                    "WHERE number < 112"
                )
            )
        }
    assert poison_exists is None
    assert rows["001_should_not_create.sql"] == "baseline"
    assert rows["001_other_historical.sql"] == "baseline"
    historical = count  # includes 112+117

    assert migrate.main(["--baseline", "--confirm-host", "127.0.0.1"]) == 0
    out2 = capsys.readouterr().out
    assert "0 filas nuevas" in out2
    with fresh_db.connect() as connection:
        assert connection.execute(
            text("SELECT COUNT(*) FROM ops.schema_migration")
        ).scalar_one() == historical

    poison.write_text(
        "CREATE TABLE IF NOT EXISTS public.baseline_poison (id INT);\n-- changed\n",
        encoding="utf-8",
    )
    assert migrate.main(["--baseline", "--confirm-host", "127.0.0.1"]) == 1
    err = capsys.readouterr().err
    assert "otro checksum" in err
    with fresh_db.connect() as connection:
        assert (
            connection.execute(
                text("SELECT to_regclass('public.baseline_poison')")
            ).scalar_one()
            is None
        )
