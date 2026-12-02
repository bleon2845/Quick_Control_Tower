"""Engine y limpieza de la base de prueba. Solo QCT_TEST_DATABASE_URL local."""

from __future__ import annotations

import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from tests.postgres_guard import assert_local_test_database, missing_test_database

_SYSTEM_SCHEMAS = frozenset(
    {
        "pg_catalog",
        "information_schema",
        "pg_toast",
    }
)


def require_test_database_url() -> str:
    """URL de prueba o skip. Nunca lee DATABASE_URL ni .env."""
    url = os.environ.get("QCT_TEST_DATABASE_URL", "").strip()
    if not url:
        missing_test_database(
            "QCT_TEST_DATABASE_URL no está definida; se omiten las pruebas de integración. "
            "Usa scripts/test-db.ps1 test."
        )
    assert_local_test_database(url)
    return url


def make_test_engine(url: str) -> Engine:
    """Crea un engine dentro de tests/. No usa qct.core ni services.database."""
    assert_local_test_database(url)
    return create_engine(url, pool_pre_ping=True, pool_size=1, max_overflow=0)


def wipe_database(engine: Engine) -> None:
    """Borra esquemas de usuario y recrea public. Solo tras assert_local_test_database."""
    with engine.begin() as connection:
        rows = connection.execute(
            text(
                """
                SELECT nspname
                FROM pg_namespace
                WHERE nspname NOT LIKE 'pg\\_%' ESCAPE '\\'
                  AND nspname <> 'information_schema'
                ORDER BY nspname
                """
            )
        ).scalars()
        for name in rows:
            if name in _SYSTEM_SCHEMAS:
                continue
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{name}" CASCADE'))
        connection.execute(text("CREATE SCHEMA IF NOT EXISTS public"))
        connection.execute(text("GRANT ALL ON SCHEMA public TO PUBLIC"))


def execute_sql_file(engine: Engine, path: object) -> None:
    """Ejecuta un .sql completo sin interpretar % como parámetro."""
    body = path.read_text(encoding="utf-8")  # type: ignore[attr-defined]
    with engine.begin() as connection:
        connection.exec_driver_sql(body, execution_options={"no_parameters": True})


def ensure_minimal_public_freight_quotes(engine: Engine) -> None:
    """Estructura mínima para poder aplicar scripts/116 sin el esquema legado completo.

    Columnas y origen (no inventadas):
    - quote_number, service_type: scripts/083_public_freight_quotes.sql
    - cost_amount, sale_amount: scripts/094_public_freight_quotes_local_pricing.sql
    - quote_status: scripts/095_public_freight_quotes_preparer_status.sql
    - price_confirmed, client_submitted: scripts/100_public_freight_quotes_drayage_price_pending.sql
      (116 solo añade/refuerza client_submitted y el CHECK)
    """
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE IF NOT EXISTS public_freight_quotes (
                id BIGSERIAL PRIMARY KEY,
                quote_number TEXT NOT NULL UNIQUE,
                service_type TEXT NOT NULL,
                quote_status TEXT,
                sale_amount NUMERIC(12, 2),
                cost_amount NUMERIC(12, 2),
                price_confirmed BOOLEAN,
                client_submitted BOOLEAN NOT NULL DEFAULT FALSE
            )
            """,
            execution_options={"no_parameters": True},
        )
