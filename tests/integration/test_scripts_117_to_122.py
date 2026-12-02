"""Scripts 117–122 aplicados dos veces: con la base vacía y con las tablas heredadas.

Producción puede no tener alguna tabla que hoy crea un ETL al correr (por ejemplo,
bi_smart_services_report_all). Si una migración fallara por eso, migrate.py --apply
se detendría a mitad del lote.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_REGISTRY = _ROOT / "scripts" / "112_ops_schema_migration.sql"
_SCRIPTS = tuple(
    sorted(
        path
        for path in (_ROOT / "scripts").glob("1[12][0-9]_*.sql")
        if 117 <= int(path.name[:3]) <= 122
    )
)

pytestmark = pytest.mark.integration


def _apply_twice(engine: Engine) -> None:
    execute_sql_file(engine, _REGISTRY)
    for path in _SCRIPTS:
        execute_sql_file(engine, path)
        execute_sql_file(engine, path)


def _legacy_tables(engine: Engine) -> None:
    """Estructura mínima previa a 118–122, tomada de los scripts y del código que copian."""
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            -- 026_quickbooks_primus.sql en bases viejas: PK en num.
            CREATE TABLE public.quickbooks (
                num TEXT PRIMARY KEY,
                date DATE,
                entity TEXT
            );
            INSERT INTO public.quickbooks (num, date, entity)
            VALUES ('A-1', DATE '2026-01-05', 'BJ'), ('A-2', DATE '2026-01-06', 'QL');

            -- 087/088: snapshot de storage con PK anterior y un duplicado por día.
            CREATE TABLE public.warehouse_storage_location (
                etl_date DATE,
                client_id INTEGER NOT NULL,
                product_in_location_id INTEGER NOT NULL,
                captured_at TIMESTAMPTZ NOT NULL,
                PRIMARY KEY (client_id, product_in_location_id, captured_at)
            );
            INSERT INTO public.warehouse_storage_location VALUES
                (DATE '2026-11-01', 1, 10, TIMESTAMPTZ '2026-11-01 05:00+00'),
                (DATE '2026-11-01', 1, 10, TIMESTAMPTZ '2026-11-01 06:00+00'),
                (DATE '2026-11-02', 1, 10, TIMESTAMPTZ '2026-11-02 05:00+00');

            -- schema_bootstrap.py antes del cambio de nombre.
            CREATE TABLE public.bi_smart_services_report_all (
                id INTEGER PRIMARY KEY,
                source_created_at TIMESTAMPTZ
            );
            CREATE INDEX idx_bi_smart_services_report_all_created_at
                ON public.bi_smart_services_report_all (source_created_at);

            -- 003_bigin_activity.sql, sin columnas promovidas.
            CREATE TABLE public.bigin_activity (id TEXT PRIMARY KEY);

            -- Tablas viejas de QuickApp que el código borra.
            CREATE TABLE public.quotes_quickapp (id INTEGER);
            CREATE TABLE public.quotes_consolidated (id INTEGER);
            """,
            execution_options={"no_parameters": True},
        )


def test_scripts_117_to_122_are_the_expected_files() -> None:
    assert [path.name[:3] for path in _SCRIPTS] == ["117", "118", "119", "120", "121", "122"]


def test_scripts_117_to_122_apply_twice_on_an_empty_database(fresh_db: Engine) -> None:
    _apply_twice(fresh_db)

    with fresh_db.connect() as connection:
        for table in (
            "quickbooks",
            "warehouse_storage_location",
            "bi_smart_services_report_all",
            "bigin_activity",
        ):
            assert connection.execute(
                text("SELECT to_regclass(:name)"), {"name": f"public.{table}"}
            ).scalar_one() is None, f"{table} no debe crearse en una base vacía"


def test_scripts_117_to_122_update_existing_legacy_tables(fresh_db: Engine) -> None:
    _legacy_tables(fresh_db)
    _apply_twice(fresh_db)

    with fresh_db.connect() as connection:
        quickbooks_pk = connection.execute(
            text(
                """
                SELECT array_agg(a.attname::text)
                FROM pg_constraint c
                JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
                WHERE c.conrelid = 'public.quickbooks'::regclass AND c.contype = 'p'
                """
            )
        ).scalar_one()
        assert quickbooks_pk == ["id"]
        assert connection.execute(text("SELECT count(*) FROM public.quickbooks")).scalar_one() == 2

        storage_rows = connection.execute(
            text(
                "SELECT etl_date, captured_at FROM public.warehouse_storage_location "
                "ORDER BY etl_date"
            )
        ).all()
        assert len(storage_rows) == 2
        assert storage_rows[0].captured_at.hour == 6

        bi_columns = set(
            connection.execute(
                text(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'bi_smart_services_report_all'
                    """
                )
            ).scalars()
        )
        assert "fecha_solicitud" in bi_columns
        assert "source_created_at" not in bi_columns
        assert connection.execute(
            text("SELECT to_regclass('public.idx_bi_smart_services_report_all_fecha_solicitud')")
        ).scalar_one()
        assert connection.execute(
            text("SELECT to_regclass('public.idx_bi_smart_services_report_all_created_at')")
        ).scalar_one() is None

        bigin_columns = set(
            connection.execute(
                text(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'bigin_activity'
                    """
                )
            ).scalars()
        )
        assert {"se_module", "related_module", "call_duration_in_seconds"} <= bigin_columns
        assert len(bigin_columns) == 32

        for table in ("quotes_quickapp", "quotes_consolidated"):
            assert connection.execute(
                text("SELECT to_regclass(:name)"), {"name": f"public.{table}"}
            ).scalar_one() is None
