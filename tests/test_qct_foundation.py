"""Base de qct: sin conexión, con transacción y con migraciones cerradas."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.core.errors import UnitOfWorkError
from tests.architecture.analyzer import Finding, analyze

_ROOT = Path(__file__).resolve().parents[1]


class _Transaction:
    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.rolled_back = True


class _Connection:
    def __init__(self) -> None:
        self.transaction = _Transaction()
        self.closed = False

    def begin(self) -> _Transaction:
        return self.transaction

    def close(self) -> None:
        self.closed = True


class _Engine:
    def __init__(self) -> None:
        self.connection = _Connection()
        self.connects = 0

    def connect(self) -> _Connection:
        self.connects += 1
        return self.connection


def _migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_import_qct_does_not_create_an_engine() -> None:
    import qct
    import qct.core.db.engine as engine_mod

    assert qct.__doc__
    engine_mod.reset_engine_cache()
    assert engine_mod._engine is None


def test_engine_is_lazy_and_rds_requires_ssl(monkeypatch: pytest.MonkeyPatch) -> None:
    import qct.core.db.engine as engine_mod

    engine_mod.reset_engine_cache()
    created: list[tuple[str, dict[str, object]]] = []

    def fake_create(url: str, **kwargs: object) -> object:
        created.append((url, kwargs))
        return object()

    monkeypatch.setattr(engine_mod, "create_engine", fake_create)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg2://user:secret@mydb.abc.us-east-1.rds.amazonaws.com:5432/qct",
    )
    monkeypatch.delenv("QCT_PROCESS", raising=False)
    first = engine_mod.get_engine()
    second = engine_mod.get_engine()
    assert first is second
    assert len(created) == 1
    url, kwargs = created[0]
    assert "sslmode=require" in url
    assert "secret" in url
    assert kwargs["pool_size"] == 5
    assert kwargs["max_overflow"] == 5
    connect_args = kwargs["connect_args"]
    assert isinstance(connect_args, dict)
    assert connect_args["options"] == "-c statement_timeout=30000"
    engine_mod.reset_engine_cache()


def test_worker_etl_uses_its_own_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    import qct.core.db.engine as engine_mod

    engine_mod.reset_engine_cache()
    created: list[dict[str, object]] = []
    monkeypatch.setattr(
        engine_mod,
        "create_engine",
        lambda url, **kwargs: created.append(kwargs) or object(),
    )
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://user:secret@127.0.0.1:5432/qct")
    monkeypatch.setenv("QCT_PROCESS", "worker-etl")
    engine_mod.get_engine()
    assert created[0]["pool_size"] == 2
    assert created[0]["max_overflow"] == 1
    connect_args = created[0]["connect_args"]
    assert isinstance(connect_args, dict)
    assert connect_args["options"] == "-c statement_timeout=900000"
    engine_mod.reset_engine_cache()


def test_config_prefers_environment_then_dotenv_then_toml(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import qct.core.config as config

    env_file = tmp_path / ".env"
    secrets = tmp_path / "secrets.toml"
    env_file.write_text('SAMPLE_KEY=from-dotenv\n', encoding="utf-8")
    secrets.write_text('SAMPLE_KEY = "from-toml"\n', encoding="utf-8")
    monkeypatch.setattr(config, "_ENV_PATH", env_file)
    monkeypatch.setattr(config, "_SECRETS_PATH", secrets)
    monkeypatch.delenv("SAMPLE_KEY", raising=False)
    assert config.get_config_value("SAMPLE_KEY") == "from-dotenv"
    monkeypatch.setenv("SAMPLE_KEY", "from-env")
    assert config.get_config_value("SAMPLE_KEY") == "from-env"
    env_file.write_text("", encoding="utf-8")
    monkeypatch.delenv("SAMPLE_KEY", raising=False)
    assert config.get_config_value("SAMPLE_KEY") == "from-toml"


def test_unit_of_work_commits_on_success() -> None:
    engine = _Engine()
    with SqlUnitOfWork(engine):
        pass
    assert engine.connects == 1
    assert engine.connection.transaction.committed is True
    assert engine.connection.transaction.rolled_back is False
    assert engine.connection.closed is True


def test_unit_of_work_rolls_back_on_error() -> None:
    engine = _Engine()
    with pytest.raises(RuntimeError, match="fallo"):
        with SqlUnitOfWork(engine):
            raise RuntimeError("fallo")
    assert engine.connection.transaction.committed is False
    assert engine.connection.transaction.rolled_back is True
    assert engine.connection.closed is True


def test_publish_raises_until_outbox_exists_and_rolls_back() -> None:
    engine = _Engine()
    with pytest.raises(UnitOfWorkError, match="Outbox"):
        with SqlUnitOfWork(engine) as unit:
            unit.publish("created")
    assert not hasattr(unit, "events")
    assert engine.connection.transaction.committed is False
    assert engine.connection.transaction.rolled_back is True
    assert engine.connection.closed is True


def test_publish_outside_a_transaction_fails() -> None:
    unit = SqlUnitOfWork(_Engine())
    with pytest.raises(UnitOfWorkError, match="Outbox"):
        unit.publish("created")
    assert not hasattr(unit, "events")


def test_entering_twice_fails_and_closes_the_connection() -> None:
    engine = _Engine()
    unit = SqlUnitOfWork(engine)
    with pytest.raises(UnitOfWorkError, match="ya está abierta"):
        with unit:
            with unit:
                pass
    assert engine.connects == 1
    assert engine.connection.closed is True
    assert engine.connection.transaction.rolled_back is True
    assert unit.__exit__(None, None, None) is None


def test_apply_without_confirmation_does_not_open_the_engine(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _migrate()
    monkeypatch.setattr(
        migrate,
        "get_engine",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("engine")),
    )
    assert migrate.main(["--apply"]) == 2
    assert "confirm-host" in capsys.readouterr().err


def test_baseline_requires_confirm_host(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _migrate()
    monkeypatch.setattr(
        migrate,
        "get_engine",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("engine")),
    )
    assert migrate.main(["--baseline"]) == 2
    assert "confirm-host" in capsys.readouterr().err


def test_duplicate_managed_numbers_stop_apply(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    _write_sql(tmp_path, "112_two.sql", "SELECT 2;\n")
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 1
    err = capsys.readouterr().err
    assert "112 repetido" in err
    assert "No se aplica nada." in err
    assert engine.begins == 0


def test_confirm_host_must_match_before_apply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migrate = _migrate()
    monkeypatch.setattr(migrate, "database_host", lambda url=None: "127.0.0.1")
    calls: list[str] = []
    monkeypatch.setattr(
        migrate,
        "apply_pending",
        lambda: calls.append("apply") or 0,
    )
    monkeypatch.setattr(
        migrate,
        "get_engine",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("engine")),
    )
    assert migrate.main(["--apply", "--confirm-host", "mydb.rds.amazonaws.com"]) == 2
    assert calls == []
    assert migrate.main(["--apply", "--confirm-host", "127.0.0.1"]) == 0
    assert calls == ["apply"]


def test_remote_status_does_not_connect(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    migrate = _migrate()
    monkeypatch.setattr(
        migrate,
        "database_host",
        lambda url=None: "mydb.abc.us-east-1.rds.amazonaws.com",
    )
    monkeypatch.setattr(
        migrate,
        "get_engine",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("engine")),
    )
    assert migrate.main([]) == 0
    output = capsys.readouterr().out
    assert "112_ops_schema_migration.sql sin consultar" in output
    assert "histórica, sin registrar" in output
    assert "Nada se aplicó" in output
    assert " pendiente" not in output
    assert " aplicada" not in output


def test_migration_file_is_idempotent_and_reversible() -> None:
    script = (_ROOT / "scripts" / "112_ops_schema_migration.sql").read_text(encoding="utf-8")
    assert "CREATE SCHEMA IF NOT EXISTS ops;" in script
    assert "CREATE TABLE IF NOT EXISTS ops.schema_migration" in script
    assert "checksum" in script
    assert "applied_at" in script
    assert "applied_by" in script
    assert "DROP TABLE IF EXISTS ops.schema_migration;" in script


def test_qct_satisfies_the_architecture_guardrails() -> None:
    found = {item for item in analyze(_ROOT) if item.path.startswith("qct/")}
    assert found == set()
    managed = Finding(
        "migration_duplicate",
        "scripts/112_ops_schema_migration.sql",
        "112",
    )
    assert managed not in analyze(_ROOT)


def test_migrator_has_no_statement_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    import qct.core.db.engine as engine_mod

    engine_mod.reset_engine_cache()
    created: list[dict[str, object]] = []
    monkeypatch.setattr(
        engine_mod,
        "create_engine",
        lambda url, **kwargs: created.append(kwargs) or object(),
    )
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://user:secret@127.0.0.1:5432/qct")
    monkeypatch.delenv("QCT_PROCESS", raising=False)
    engine_mod.get_engine(process="migrator")
    assert created[0]["pool_size"] == 1
    assert created[0]["max_overflow"] == 0
    connect_args = created[0]["connect_args"]
    assert isinstance(connect_args, dict)
    assert connect_args["options"] == "-c lock_timeout=5s"
    assert "statement_timeout" not in str(connect_args["options"])
    engine_mod.reset_engine_cache()


class _RegistryRow:
    def __init__(self, number: int, checksum: str, filename: str | None = None) -> None:
        self.number = number
        self.checksum = checksum
        self.filename = filename or f"{number:03d}_stored.sql"


class _MissingTable(Exception):
    def __init__(self) -> None:
        super().__init__('relation "ops.schema_migration" does not exist')
        self.pgcode = "42P01"


class _WrappedMissing(Exception):
    def __init__(self) -> None:
        super().__init__("database error")
        self.orig = _MissingTable()


class _StatementTimeout(Exception):
    def __init__(self) -> None:
        super().__init__("canceling statement due to statement timeout")
        self.pgcode = "57014"


class _MigConnection:
    def __init__(self, engine: "_MigEngine") -> None:
        self.engine = engine

    def __enter__(self) -> "_MigConnection":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        self.engine.log.append(("exit", exc_type is None))
        return False

    def execute(self, statement: object, params: object = None) -> list[_RegistryRow]:
        sql = str(statement)
        self.engine.log.append(("execute", sql, params))
        if sql.lstrip().upper().startswith("SELECT"):
            if self.engine.read_error is not None:
                raise self.engine.read_error
            return list(self.engine.rows)
        if self.engine.fail_insert:
            raise RuntimeError("insert fallo")
        return []

    def exec_driver_sql(self, sql: str, *args: object, **kwargs: object) -> None:
        self.engine.log.append(("sql", sql))
        if self.engine.fail_sql and self.engine.fail_sql in sql:
            raise RuntimeError("fallo de migracion")


class _MigEngine:
    def __init__(
        self,
        rows: list[_RegistryRow] | None = None,
        read_error: Exception | None = None,
        fail_sql: str | None = None,
        fail_insert: bool = False,
    ) -> None:
        self.rows = rows or []
        self.read_error = read_error
        self.fail_sql = fail_sql
        self.fail_insert = fail_insert
        self.log: list[object] = []
        self.begins = 0

    def connect(self) -> _MigConnection:
        self.log.append("connect")
        return _MigConnection(self)

    def execution_options(self, **kwargs: object) -> "_MigEngine":
        self.log.append(("engine-options", kwargs))
        return self

    def begin(self) -> _MigConnection:
        self.begins += 1
        self.log.append("begin")
        return _MigConnection(self)


def _use_scripts(migrate: object, monkeypatch: pytest.MonkeyPatch, engine: _MigEngine, folder: Path) -> list[object]:
    seen: list[object] = []

    def engine_for(process: str | None = None) -> _MigEngine:
        seen.append(process)
        return engine

    monkeypatch.setattr(migrate, "_SCRIPTS", folder)
    monkeypatch.setattr(migrate, "get_engine", engine_for)
    monkeypatch.setattr(migrate, "database_host", lambda url=None: "127.0.0.1")
    return seen


def _write_sql(folder: Path, name: str, body: str) -> Path:
    path = folder / name
    path.write_text(body, encoding="utf-8")
    return path


def test_missing_table_is_distinct_from_other_registry_errors() -> None:
    migrate = _migrate()

    class _MessageOnly(Exception):
        pass

    assert migrate._is_missing_registry(_MissingTable())
    assert migrate._is_missing_registry(_WrappedMissing())
    assert migrate._is_missing_registry(
        _MessageOnly('relation "ops.schema_migration" does not exist')
    )
    assert not migrate._is_missing_registry(_StatementTimeout())
    assert not migrate._is_missing_registry(RuntimeError("schema_migration is locked"))


def test_percent_is_sent_as_text_not_as_a_parameter() -> None:
    seen: list[tuple[object, ...]] = []

    class _Driver:
        def exec_driver_sql(
            self,
            sql: str,
            parameters: object = None,
            execution_options: object = None,
        ) -> None:
            seen.append((sql, parameters, execution_options))

    migrate = _migrate()
    migrate.execute_literal(_Driver(), "SELECT 'ab' LIKE '%x%'")
    assert seen == [
        ("SELECT 'ab' LIKE '%x%'", None, {"no_parameters": True}),
    ]


def test_each_migration_keeps_its_own_transaction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_sql(tmp_path, "112_one.sql", "SELECT 1;\nSELECT 2;\n")
    _write_sql(tmp_path, "113_two.sql", "SELECT 3;\n")
    engine = _MigEngine()
    migrate = _migrate()
    seen = _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 0
    assert seen == ["migrator"]
    assert engine.begins == 2
    sql = [item[1] for item in engine.log if isinstance(item, tuple) and item[0] == "sql"]
    assert sql == ["SELECT 1;\nSELECT 2;\n", "SELECT 3;\n"]
    exits = [item[1] for item in engine.log if isinstance(item, tuple) and item[0] == "exit"]
    assert exits == [True, True, True]


def test_a_failed_migration_keeps_the_previous_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    _write_sql(tmp_path, "113_two.sql", "SELECT boom;\n")
    engine = _MigEngine(fail_sql="boom")
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 1
    assert engine.begins == 2
    exits = [item[1] for item in engine.log if isinstance(item, tuple) and item[0] == "exit"]
    assert exits == [True, True, False]
    error = capsys.readouterr().err
    assert "113_two.sql" in error
    assert "Las anteriores quedan aplicadas" in error


def test_no_transaction_marker_runs_one_statement_then_registers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "-- qct:no-transaction\nCREATE INDEX CONCURRENTLY idx_sample ON sample (id);\n"
    _write_sql(tmp_path, "112_index.sql", body)
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 0
    assert ("engine-options", {"isolation_level": "AUTOCOMMIT"}) in engine.log
    sql_at = engine.log.index(("sql", body))
    begin_at = engine.log.index("begin")
    assert sql_at < begin_at
    inserts = [item for item in engine.log if isinstance(item, tuple) and item[0] == "execute"]
    assert inserts[-1][2]["filename"] == "112_index.sql"
    assert engine.begins == 1


def test_no_transaction_marker_rejects_more_than_one_statement(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    _write_sql(tmp_path, "113_bad.sql", "-- qct:no-transaction\nSELECT 1;\nSELECT 2;\n")
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 1
    assert engine.begins == 1
    assert "113_bad.sql" in capsys.readouterr().err


def test_no_transaction_registration_failure_is_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(tmp_path, "112_index.sql", "-- qct:no-transaction\nSELECT 1;\n")
    engine = _MigEngine(fail_insert=True)
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 1
    error = capsys.readouterr().err
    assert "no quedó registrada" in error
    assert any(isinstance(item, tuple) and item[0] == "sql" for item in engine.log)


def test_like_pattern_is_escaped_inside_a_migration(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "SELECT 'ab' LIKE '%x%';\n"
    _write_sql(tmp_path, "112_like.sql", body)
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 0
    assert ("sql", body) in engine.log


def test_missing_registry_is_not_a_hard_stop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    engine = _MigEngine(read_error=_WrappedMissing())
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.main(["--status"]) == 0
    assert "La tabla ops.schema_migration no existe." in capsys.readouterr().out
    assert migrate.apply_pending() == 0
    assert engine.begins == 1


def test_other_registry_errors_stop_without_applying(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    engine = _MigEngine(read_error=_StatementTimeout())
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.main(["--status"]) == 1
    assert migrate.apply_pending() == 1
    assert engine.begins == 0
    error = capsys.readouterr().err
    assert error.count("No se aplica nada.") == 2
    assert "schema_migration no existe" not in error


def test_changed_checksum_stops_status_and_apply(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    migrate = _migrate()
    engine = _MigEngine(rows=[_RegistryRow(112, "0" * 64, "112_one.sql")])
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert path.read_text(encoding="utf-8")
    assert migrate.main(["--status"]) == 1
    assert migrate.apply_pending() == 1
    assert engine.begins == 0
    captured = capsys.readouterr()
    assert "112_one.sql checksum distinto" in captured.out
    assert "112_one.sql checksum distinto" in captured.err
    assert "No se aplica nada." in captured.err


def test_matching_checksum_is_not_applied_again(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    migrate = _migrate()
    engine = _MigEngine(
        rows=[_RegistryRow(112, migrate.file_checksum(path), "112_one.sql")]
    )
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 0
    assert engine.begins == 0


_ONE_STATEMENT_SCRIPTS = (
    "DO $$\nBEGIN\n    PERFORM 1;\nEND $$;\n",
    "INSERT INTO sample (note) VALUES ('a;b');\n",
    "-- comentario;\nSELECT 1;\n",
    "/* comentario; */\nSELECT 1;\n",
    "SELECT 1 /* externo; /* interno; */ sigue; */;\n",
    "SELECT 'abx' LIKE '%x%';\n",
    'SELECT "odd;name" FROM sample;\n',
    "SELECT 'it'';s;fine';\n",
    "DO $body$\nBEGIN\n    PERFORM 'a;b';\nEND $body$;\n",
    "-- qct:no-transaction\nCREATE INDEX CONCURRENTLY idx_sample ON sample (id);\n",
)

_WHOLE_SCRIPT = """-- nota;
/* bloque; */
CREATE TABLE "weird;name" (id integer);
INSERT INTO sample (note) VALUES ('a;b');
DO $$
BEGIN
    PERFORM 'x;y';
END $$;
DO $body$
BEGIN
    PERFORM 1;
END $body$;
SELECT 'abx' LIKE '%x%';
"""


def test_scanner_ignores_semicolons_inside_quotes_dollars_and_comments() -> None:
    migrate = _migrate()
    for script in _ONE_STATEMENT_SCRIPTS:
        assert len(migrate.sql_statements(script)) == 1, script
    two = "-- qct:no-transaction\nSELECT 'a;b';\nSELECT 2;\n"
    assert len(migrate.sql_statements(two)) == 2
    dollar_then_second = "DO $$\nBEGIN\n    PERFORM 'a;b';\nEND $$;\nSELECT 1;\n"
    assert len(migrate.sql_statements(dollar_then_second)) == 2
    assert migrate.sql_statements("SELECT $1;\nSELECT $2;\n") == ["SELECT $1", "SELECT $2"]


def test_normal_migration_sends_the_whole_script(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_sql(tmp_path, "112_cases.sql", _WHOLE_SCRIPT)
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert len(migrate.sql_statements(_WHOLE_SCRIPT)) > 1
    assert migrate.apply_pending() == 0
    assert engine.begins == 1
    sql = [item[1] for item in engine.log if isinstance(item, tuple) and item[0] == "sql"]
    assert sql == [_WHOLE_SCRIPT]


def test_no_transaction_accepts_one_statement_with_internal_semicolons(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "-- qct:no-transaction\nDO $$\nBEGIN\n    PERFORM 'a;b';\nEND $$;\n"
    _write_sql(tmp_path, "112_one.sql", body)
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 0
    assert ("sql", body) in engine.log
    assert engine.begins == 1


def test_no_transaction_rejects_two_statements_with_internal_semicolons(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_sql(
        tmp_path,
        "112_two.sql",
        "-- qct:no-transaction\nSELECT 'a;b';\nSELECT 2;\n",
    )
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 1
    assert engine.begins == 0
    assert "112_two.sql" in capsys.readouterr().err


def test_script_and_module_entry_points_do_not_connect() -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = "postgresql+psycopg2://blocked:blocked@127.0.0.1:1/blocked"
    env["PYTHONIOENCODING"] = "utf-8"
    script = subprocess.run(
        [sys.executable, str(_ROOT / "scripts" / "migrate.py"), "--baseline"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )
    module = subprocess.run(
        [sys.executable, "-m", "scripts.migrate", "--baseline"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )
    assert script.returncode == 2, script.stderr
    assert module.returncode == 2, module.stderr
    assert "confirm-host" in script.stderr
    assert "confirm-host" in module.stderr


def test_apply_prints_each_migration_and_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    one = _write_sql(tmp_path, "112_one.sql", "SELECT 1;\n")
    two = _write_sql(tmp_path, "113_two.sql", "SELECT 2;\n")
    engine = _MigEngine()
    migrate = _migrate()
    _use_scripts(migrate, monkeypatch, engine, tmp_path)
    assert migrate.apply_pending() == 0
    out = capsys.readouterr().out
    assert "112 112_one.sql aplicada" in out
    assert "113 113_two.sql aplicada" in out
    assert "Aplicadas: 2." in out

    already = _MigEngine(
        rows=[
            _RegistryRow(112, migrate.file_checksum(one), "112_one.sql"),
            _RegistryRow(113, migrate.file_checksum(two), "113_two.sql"),
        ]
    )
    _use_scripts(migrate, monkeypatch, already, tmp_path)
    assert migrate.apply_pending() == 0
    out2 = capsys.readouterr().out
    assert "No había migraciones pendientes." in out2
    assert "aplicada" not in out2


def test_check_expects_public_schema_and_drops_retired_mvs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_sql(
        tmp_path,
        "045_kpi_analytics_perf.sql",
        "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_inbound_monthly_kpi AS SELECT 1;\n"
        "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_inbound_monthly_ontime AS SELECT 1;\n"
        "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_outbound_monthly_kpi AS SELECT 1;\n"
        "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_outbound_monthly_ontime AS SELECT 1;\n",
    )
    _write_sql(
        tmp_path,
        "012_mintsoft_asn_list.sql",
        "CREATE TABLE IF NOT EXISTS public.mintsoft_asn_list (id INT);\n",
    )
    _write_sql(
        tmp_path,
        "015_mintsoft_asn_analytics.sql",
        "CREATE TABLE IF NOT EXISTS public.mintsoft_asn_analytics (id INT);\n",
    )
    _write_sql(
        tmp_path,
        "112_probe.sql",
        "CREATE TABLE IF NOT EXISTS public.check_probe (id INT);\n",
    )
    migrate = _migrate()
    monkeypatch.setattr(migrate, "_SCRIPTS", tmp_path)
    expected = migrate.expected_check_relations()
    assert ("public", "public", "SCHEMA") in expected
    assert ("public", "check_probe", "TABLE") in expected
    assert ("public", "mv_inbound_monthly_kpi", "MATERIALIZED VIEW") not in expected
    assert ("public", "mv_inbound_monthly_ontime", "MATERIALIZED VIEW") not in expected
    assert ("public", "mv_outbound_monthly_kpi", "MATERIALIZED VIEW") not in expected
    assert ("public", "mv_outbound_monthly_ontime", "MATERIALIZED VIEW") not in expected
    assert ("public", "mintsoft_asn_list", "TABLE") not in expected
    assert ("public", "mintsoft_asn_analytics", "TABLE") not in expected
    assert ("staging", "mintsoft_asn_line", "TABLE") in expected
    assert ("analytics", "asn_line", "TABLE") in expected
    assert ("public", "mintsoft_asn_list", "VIEW") in expected
    assert ("public", "mintsoft_asn_analytics", "VIEW") in expected
    assert ("staging", "mintsoft_order_line", "TABLE") in expected
    assert ("staging", "mintsoft_order_namevalue", "TABLE") in expected
    assert ("analytics", "order_line", "TABLE") in expected
    assert ("analytics", "overview_order_line", "TABLE") in expected
    assert ("analytics", "overview_snapshot_run", "TABLE") in expected
    assert ("analytics", "overview_snapshot_section", "TABLE") in expected
    assert ("analytics", "overview_snapshot_order", "TABLE") in expected
    assert ("analytics", "overview_snapshot_status", "TABLE") in expected
    assert ("public", "mintsoft_orders_new", "VIEW") in expected
    assert ("analytics", "inbound_monthly_kpi_archive", "TABLE") in expected
    assert ("analytics", "outbound_monthly_ontime_recent", "TABLE") in expected
    assert ("warehouse", "in_full_issue", "TABLE") in expected
    assert ("warehouse", "in_full_order", "VIEW") in expected
    assert ("warehouse", "on_time_issue", "TABLE") in expected
    assert ("warehouse", "outbound_ontime_override", "TABLE") in expected
    assert ("public", "kpi_in_full_order", "VIEW") in expected


def test_check_ignores_create_inside_sql_comments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_sql(
        tmp_path,
        "124_layers.sql",
        "-- Riesgo: bajo. Solo CREATE SCHEMA IF NOT EXISTS; no toca tablas.\n"
        "/* CREATE TABLE ghost (id INT); */\n"
        "CREATE SCHEMA IF NOT EXISTS analytics;\n",
    )
    migrate = _migrate()
    monkeypatch.setattr(migrate, "_SCRIPTS", tmp_path)
    expected = migrate.expected_relations_from_scripts()
    assert expected == {("analytics", "analytics", "SCHEMA")}
