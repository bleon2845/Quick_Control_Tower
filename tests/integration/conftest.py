"""Fixtures de integración: solo QCT_TEST_DATABASE_URL en host local."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy.engine import Engine

from tests import conftest as root_conftest
from tests.integration.db import make_test_engine, require_test_database_url, wipe_database


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """Valida QCT_TEST_DATABASE_URL una vez por sesión. No abre conexión."""
    return require_test_database_url()


@pytest.fixture
def integration_engine(
    test_database_url: str,
    postgres_policy: None,
) -> Iterator[Engine]:
    """Engine por prueba. Depende de postgres_policy para abrir el candado local."""
    engine = make_test_engine(test_database_url)
    try:
        wipe_database(engine)
        root_conftest._reset_database_clients()
        yield engine
    finally:
        engine.dispose()
        root_conftest._reset_database_clients()


@pytest.fixture
def fresh_db(integration_engine: Engine) -> Engine:
    """Base vacía (wipe al crear integration_engine). Resetea flags de esquema."""
    try:
        import services.public_freight_quotes as quotes

        quotes._schema_ready = False
    except Exception:
        pass
    return integration_engine
