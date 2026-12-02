"""Script 123: borra tres tablas Mintsoft sin uso, dos veces seguidas y sin CASCADE."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from tests.integration.db import execute_sql_file

_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "123_warehouse_drop_unused_mintsoft_tables.sql"
)
_TABLES = (
    "mintsoft_analysis_container",
    "mintsoft_products_cartons",
    "mintsoft_orders_validation_run",
)

pytestmark = pytest.mark.integration


def _exists(engine: Engine, table: str) -> bool:
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT to_regclass(:name)"), {"name": f"public.{table}"}
        ).scalar_one() is not None


def test_script_123_runs_twice_on_an_empty_database(fresh_db: Engine) -> None:
    execute_sql_file(fresh_db, _SCRIPT)
    execute_sql_file(fresh_db, _SCRIPT)


def test_script_123_drops_the_three_tables(fresh_db: Engine) -> None:
    with fresh_db.begin() as connection:
        for table in _TABLES:
            connection.exec_driver_sql(f"CREATE TABLE public.{table} (id INTEGER)")

    execute_sql_file(fresh_db, _SCRIPT)
    execute_sql_file(fresh_db, _SCRIPT)

    for table in _TABLES:
        assert not _exists(fresh_db, table)


def test_script_123_stops_when_a_view_depends_on_a_table(fresh_db: Engine) -> None:
    with fresh_db.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE public.mintsoft_products_cartons (id INTEGER)")
        connection.exec_driver_sql(
            "CREATE VIEW public.v_cartons AS SELECT id FROM public.mintsoft_products_cartons"
        )

    with pytest.raises(DBAPIError):
        execute_sql_file(fresh_db, _SCRIPT)

    assert _exists(fresh_db, "mintsoft_products_cartons")
