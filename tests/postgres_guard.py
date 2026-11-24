"""Regla pura: una prueba solo puede usar PostgreSQL local."""

from __future__ import annotations

import pytest
from sqlalchemy.engine.url import make_url

LOCAL_DATABASE_HOSTS = frozenset({"localhost", "127.0.0.1", "db"})

BLOCKED_CONNECT_MESSAGE = (
    "PostgreSQL bloqueado en pruebas unitarias. "
    "Marca la prueba con @pytest.mark.integration y define QCT_TEST_DATABASE_URL "
    "con host localhost, 127.0.0.1 o db."
)


def database_host(url: str) -> str:
    """Devuelve el host de una URL SQLAlchemy, en minúsculas."""
    return (make_url(url).host or "").casefold()


def assert_local_test_database(url: str) -> str:
    """Detiene la ejecución si el host no es local."""
    host = database_host(url)
    if host not in LOCAL_DATABASE_HOSTS:
        shown = host or "un host vacío"
        raise pytest.UsageError(
            "QCT_TEST_DATABASE_URL apunta a "
            f"{shown}. Solo se permiten localhost, 127.0.0.1 o db."
        )
    return host
