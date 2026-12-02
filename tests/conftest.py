"""Aísla las pruebas de .env y de cualquier PostgreSQL que no sea local.

Este módulo se carga antes de importar la aplicación. Descarta DATABASE_URL,
bloquea las conexiones y evita que banderas locales cambien los resultados.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import psycopg2
import pytest

from tests.postgres_guard import (
    BLOCKED_CONNECT_MESSAGE,
    assert_local_test_database,
    missing_test_database,
    postgres_is_allowed,
    set_allow_postgres,
)

# Sustituye cualquier DATABASE_URL ya presente (shell o .env) antes de importar la app.
_UNIT_DATABASE_URL = "postgresql+psycopg2://blocked:blocked@127.0.0.1:1/blocked"
_ISOLATED_ABSENT = ("QCT_COOKIE_INSECURE_DEV", "QCT_COOKIE_SECURE")
_REAL_CONNECT = psycopg2.connect

os.environ["DATABASE_URL"] = _UNIT_DATABASE_URL
for _name in _ISOLATED_ABSENT:
    os.environ.pop(_name, None)
set_allow_postgres(False)


def _guarded_connect(*args: object, **kwargs: object):
    if postgres_is_allowed():
        return _REAL_CONNECT(*args, **kwargs)
    raise psycopg2.OperationalError(BLOCKED_CONNECT_MESSAGE)


psycopg2.connect = _guarded_connect  # type: ignore[assignment]


def _install_dotenv_guard() -> None:
    """load_dotenv no puede reponer la URL real ni las banderas locales."""
    import dotenv

    original = dotenv.load_dotenv

    def guarded(*args: object, **kwargs: object):
        preserved_url = os.environ.get("DATABASE_URL")
        preserved_absent = {key: key in os.environ for key in _ISOLATED_ABSENT}
        preserved_values = {key: os.environ.get(key) for key in _ISOLATED_ABSENT}
        test_url_before = os.environ.get("QCT_TEST_DATABASE_URL")
        try:
            return original(*args, **kwargs)
        finally:
            if preserved_url is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = preserved_url
            for key in _ISOLATED_ABSENT:
                if preserved_absent[key]:
                    value = preserved_values[key]
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
                else:
                    os.environ.pop(key, None)
            test_url = os.environ.get("QCT_TEST_DATABASE_URL")
            if test_url and test_url != test_url_before:
                assert_local_test_database(test_url)

    dotenv.load_dotenv = guarded  # type: ignore[assignment]
    dotenv.main.load_dotenv = guarded  # type: ignore[assignment]


_install_dotenv_guard()


def _reset_database_clients() -> None:
    """Suelta engines y settings cacheados para que no conserven la URL anterior."""
    try:
        from services import database
    except Exception:
        database = None
    if database is not None:
        engine = getattr(database, "_engine", None)
        if engine is not None:
            engine.dispose()
        database._engine = None
        database._engine_url = None
    try:
        from qct.core.db.engine import reset_engine_cache
    except Exception:
        reset_engine_cache = None
    if reset_engine_cache is not None:
        reset_engine_cache()
    try:
        from qct.core.db.schema_guard import reset_schema_guard_cache
    except Exception:
        reset_schema_guard_cache = None
    if reset_schema_guard_cache is not None:
        reset_schema_guard_cache()
    try:
        from api.app.config import get_settings
    except Exception:
        return
    get_settings.cache_clear()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: se conecta a PostgreSQL solo con QCT_TEST_DATABASE_URL local",
    )
    test_url = os.environ.get("QCT_TEST_DATABASE_URL", "").strip()
    if test_url:
        assert_local_test_database(test_url)


@pytest.fixture(autouse=True)
def postgres_policy(request: pytest.FixtureRequest) -> Iterator[None]:
    """Bloquea PostgreSQL salvo en pruebas marcadas integration."""
    if request.node.get_closest_marker("integration") is None:
        os.environ["DATABASE_URL"] = _UNIT_DATABASE_URL
        set_allow_postgres(False)
        yield
        return

    test_url = os.environ.get("QCT_TEST_DATABASE_URL", "").strip()
    if not test_url:
        missing_test_database(
            "QCT_TEST_DATABASE_URL no está definida; se omiten las pruebas de integración. "
            "Usa scripts/test-db.ps1 test (host local 127.0.0.1:5433)."
        )
    assert_local_test_database(test_url)
    os.environ["DATABASE_URL"] = test_url
    set_allow_postgres(True)
    _reset_database_clients()
    try:
        yield
    finally:
        set_allow_postgres(False)
        os.environ["DATABASE_URL"] = _UNIT_DATABASE_URL
        _reset_database_clients()
