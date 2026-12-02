"""Regla pura: una prueba solo puede usar PostgreSQL local."""

from __future__ import annotations

import os

import pytest
from sqlalchemy.engine.url import make_url

LOCAL_DATABASE_HOSTS = frozenset({"localhost", "127.0.0.1", "db"})
TEST_DATABASE_SUFFIX = "_test"

BLOCKED_CONNECT_MESSAGE = (
    "PostgreSQL bloqueado en pruebas unitarias. "
    "Marca la prueba con @pytest.mark.integration y define QCT_TEST_DATABASE_URL "
    "con host localhost, 127.0.0.1 o db."
)

# Una sola bandera para el candado de psycopg2 (conftest y fixtures de integration).
_ALLOW_POSTGRES = False


def set_allow_postgres(allowed: bool) -> None:
    global _ALLOW_POSTGRES
    _ALLOW_POSTGRES = bool(allowed)


def postgres_is_allowed() -> bool:
    return _ALLOW_POSTGRES


def database_host(url: str) -> str:
    """Devuelve el host de una URL SQLAlchemy, en minúsculas."""
    return (make_url(url).host or "").casefold()


def assert_local_test_database(url: str) -> str:
    """Detiene la ejecución si el host no es local o la base no termina en _test.

    Las pruebas de integración borran todos los esquemas. El sufijo evita que una
    base local de desarrollo (por ejemplo, la del puerto 5432) se borre por error.
    """
    host = database_host(url)
    if host not in LOCAL_DATABASE_HOSTS:
        shown = host or "un host vacío"
        raise pytest.UsageError(
            "QCT_TEST_DATABASE_URL apunta a "
            f"{shown}. Solo se permiten localhost, 127.0.0.1 o db."
        )
    name = make_url(url).database or ""
    if not name.endswith(TEST_DATABASE_SUFFIX):
        raise pytest.UsageError(
            f"QCT_TEST_DATABASE_URL usa la base '{name}'. Las pruebas de integración "
            f"la vacían: el nombre debe terminar en '{TEST_DATABASE_SUFFIX}' (por ejemplo, qct_test)."
        )
    return host


def integration_required() -> bool:
    """En la CI, una prueba integration sin base debe fallar, no omitirse."""
    return os.environ.get("QCT_REQUIRE_INTEGRATION", "").strip() == "1"


def missing_test_database(message: str) -> None:
    """Omite la prueba en local; la hace fallar si QCT_REQUIRE_INTEGRATION=1."""
    if integration_required():
        pytest.fail("QCT_REQUIRE_INTEGRATION=1: " + message)
    pytest.skip(message)
