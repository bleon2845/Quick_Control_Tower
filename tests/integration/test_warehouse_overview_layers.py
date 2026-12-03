"""Capas Overview: script 129, vistas, FKs y writers (sin red)."""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import reset_schema_guard_cache
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

_OVERVIEW_BASE: tuple[str, ...] = (
    "055_mintsoft_orders_new.sql",
    "056_mintsoft_orders_new_rebuild.sql",
    "057_mintsoft_orders_new_add_lastupdated.sql",
    "058_mintsoft_orders_new_item_sku_numeric.sql",
    "060_mintsoft_orders_new_operational_metrics.sql",
    "061_operational_overview_snapshots.sql",
    "102_operational_overview_snapshot_status.sql",
)

_LAYER_SCRIPTS: tuple[str, ...] = (
    "124_ops_create_layer_schemas.sql",
    "129_warehouse_move_overview_to_analytics.sql",
)

pytestmark = pytest.mark.integration


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_overview_layers", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _orders_fingerprint(conn, relation: str) -> list[tuple[object, ...]]:
    return list(
        conn.execute(
            text(
                f"""
                SELECT UPPER(TRIM("ORDER_STATUS_NAME")),
                       COUNT(*)::int,
                       COUNT(DISTINCT "ORDERNUMBER")::int
                FROM {relation}
                GROUP BY 1
                ORDER BY 1
                """
            )
        ).fetchall()
    )


def _seed_overview_rows(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO mintsoft_orders_new (
                    "CLIENT_ID", "ORDER_ID", "ORDER_ITEM_ID",
                    "CLIENTSHORTNAME", "ORDERNUMBER", "ORDER_STATUS_NAME",
                    "ITEM_SKU", "ITEM_QUANTITY", "ORDERDATE"
                )
                VALUES
                    (1, 10, 0, 'ACME', 'ORD-10', 'NEW', 1, 2, now()),
                    (1, 11, 0, 'ACME', 'ORD-11', 'DESPATCHED', 1, 1, now())
                """
            )
        )
        run_id = conn.execute(
            text(
                """
                INSERT INTO operational_overview_snapshot_run (
                    captured_at, etl_finished_at, total_orders
                )
                VALUES (now(), now(), 2)
                RETURNING id
                """
            )
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO operational_overview_snapshot_section (
                    snapshot_run_id, section_key, order_count, line_count, unit_count, share_pct
                )
                VALUES
                    (:run_id, 'unprocessed', 1, 1, 2, 50),
                    (:run_id, 'finished', 1, 1, 1, 50)
                """
            ),
            {"run_id": run_id},
        )
        conn.execute(
            text(
                """
                INSERT INTO operational_overview_snapshot_order (
                    snapshot_run_id, section_key, order_number
                )
                VALUES
                    (:run_id, 'unprocessed', 'ORD-10'),
                    (:run_id, 'finished', 'ORD-11')
                """
            ),
            {"run_id": run_id},
        )
        conn.execute(
            text(
                """
                INSERT INTO operational_overview_snapshot_status (
                    snapshot_run_id, client_shortname, status, order_count
                )
                VALUES
                    (:run_id, 'ACME', 'NEW', 1),
                    (:run_id, 'ACME', 'DESPATCHED', 1)
                """
            ),
            {"run_id": run_id},
        )


def test_script_129_applies_twice_on_empty_database(fresh_db: Engine) -> None:
    _apply(fresh_db, _LAYER_SCRIPTS)
    _apply(fresh_db, _LAYER_SCRIPTS)
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regnamespace('analytics')")).scalar_one()
        assert conn.execute(text("SELECT to_regclass('analytics.overview_order_line')")).scalar_one() is None
        assert conn.execute(text("SELECT to_regclass('public.mintsoft_orders_new')")).scalar_one() is None


def test_129_moves_rows_fks_and_is_idempotent(fresh_db: Engine) -> None:
    _apply(fresh_db, _OVERVIEW_BASE)
    _seed_overview_rows(fresh_db)

    with fresh_db.connect() as conn:
        before_orders = conn.execute(text("SELECT count(*) FROM mintsoft_orders_new")).scalar_one()
        before_runs = conn.execute(
            text("SELECT count(*) FROM operational_overview_snapshot_run")
        ).scalar_one()
        before_status = conn.execute(
            text("SELECT count(*) FROM operational_overview_snapshot_status")
        ).scalar_one()
        fp_before = _orders_fingerprint(conn, "public.mintsoft_orders_new")

    _apply(fresh_db, _LAYER_SCRIPTS)

    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.overview_order_line")).scalar_one()
            == before_orders
        )
        assert (
            conn.execute(text("SELECT count(*) FROM public.mintsoft_orders_new")).scalar_one()
            == before_orders
        )
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.overview_snapshot_run")).scalar_one()
            == before_runs
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.overview_snapshot_status")
            ).scalar_one()
            == before_status
        )
        assert _orders_fingerprint(conn, "public.mintsoft_orders_new") == fp_before
        assert _orders_fingerprint(conn, "analytics.overview_order_line") == fp_before

        kinds = conn.execute(
            text(
                """
                SELECT c.relname, c.relkind
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relname IN (
                    'mintsoft_orders_new',
                    'operational_overview_snapshot_run',
                    'operational_overview_snapshot_section',
                    'operational_overview_snapshot_order',
                    'operational_overview_snapshot_status'
                  )
                ORDER BY 1
                """
            )
        ).fetchall()
        assert all(kind == "v" for _, kind in kinds)

        fk_ok = conn.execute(
            text(
                """
                SELECT count(*)
                FROM analytics.overview_snapshot_status s
                JOIN analytics.overview_snapshot_run r ON r.id = s.snapshot_run_id
                """
            )
        ).scalar_one()
        assert fk_ok == before_status

        fk_defs = conn.execute(
            text(
                """
                SELECT count(*)
                FROM pg_constraint
                WHERE contype = 'f'
                  AND confrelid = 'analytics.overview_snapshot_run'::regclass
                """
            )
        ).scalar_one()
        assert fk_defs >= 3

    with fresh_db.begin() as conn:
        conn.execute(text("DELETE FROM analytics.overview_snapshot_run"))
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.overview_snapshot_status")
            ).scalar_one()
            == 0
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.overview_snapshot_section")
            ).scalar_one()
            == 0
        )

    _apply(fresh_db, ("129_warehouse_move_overview_to_analytics.sql",))
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.overview_order_line")).scalar_one()
            == before_orders
        )


def test_insert_orders_new_truncate_and_delete_modes(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _apply(fresh_db, _OVERVIEW_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    import services.etl.sync_mintsoft_orders_new as sync_new

    monkeypatch.setattr(sync_new, "engine", fresh_db)

    row = {
        "client_id": 9,
        "order_id": 100,
        "order_item_id": 0,
        "clientshortname": "ACME",
        "ordernumber": "ORD-100",
        "order_status_name": "NEW",
        "item_sku": 1,
        "item_quantity": 3,
        "atnewdate": None,
        "orderdate": datetime(2026, 11, 20, tzinfo=timezone.utc),
        "pickingstarttime": None,
        "pickingfinishtime": None,
        "pickinguser": None,
        "requireddeliverydate": None,
        "requireddespatchdate": None,
        "despatchdate": None,
        "despatchedbyuser": None,
        "lastupdated": None,
        "waitingtime": None,
        "pickingtime": None,
        "packingtime": None,
        "priority": None,
    }

    monkeypatch.setenv("ETL_ORDERS_NEW_USE_TRUNCATE", "true")
    assert sync_new.insert_orders_new_rows([row], eng=fresh_db) == 1
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.overview_order_line")).scalar_one()
            == 1
        )

    row2 = dict(row)
    row2["order_id"] = 101
    row2["ordernumber"] = "ORD-101"
    monkeypatch.setenv("ETL_ORDERS_NEW_USE_TRUNCATE", "false")
    assert sync_new.insert_orders_new_rows([row2], eng=fresh_db) == 1
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.overview_order_line")).scalar_one()
            == 1
        )
        assert (
            conn.execute(
                text(
                    'SELECT "ORDERNUMBER" FROM analytics.overview_order_line'
                )
            ).scalar_one()
            == "ORD-101"
        )


def test_capture_snapshot_writes_analytics(fresh_db: Engine) -> None:
    _apply(fresh_db, _OVERVIEW_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO analytics.overview_order_line (
                    "CLIENT_ID", "ORDER_ID", "ORDER_ITEM_ID",
                    "CLIENTSHORTNAME", "ORDERNUMBER", "ORDER_STATUS_NAME",
                    "ITEM_QUANTITY"
                )
                VALUES (1, 50, 0, 'ACME', 'ORD-50', 'NEW', 4)
                """
            )
        )

    from services.operational_overview_snapshot import capture_operational_overview_snapshot

    run_id = capture_operational_overview_snapshot(eng=fresh_db)
    assert run_id is not None
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.overview_snapshot_run")).scalar_one()
            == 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.overview_snapshot_section")
            ).scalar_one()
            >= 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.overview_snapshot_order")
            ).scalar_one()
            >= 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.overview_snapshot_status")
            ).scalar_one()
            >= 1
        )


def test_overview_reader_fingerprint_before_and_after_move(fresh_db: Engine) -> None:
    _apply(fresh_db, ("011_etl_sync_run.sql",))
    _apply(fresh_db, _OVERVIEW_BASE)
    _seed_overview_rows(fresh_db)

    with fresh_db.connect() as conn:
        fp_before = _orders_fingerprint(conn, "public.mintsoft_orders_new")
        status_before = conn.execute(
            text(
                """
                SELECT UPPER(TRIM(s.status)), SUM(s.order_count)::int
                FROM operational_overview_snapshot_run r
                JOIN operational_overview_snapshot_status s ON s.snapshot_run_id = r.id
                GROUP BY 1 ORDER BY 1
                """
            )
        ).fetchall()

    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    # staging vacío para last-week (hourly lo consulta)
    with fresh_db.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS staging"))
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS staging.mintsoft_order_line (
                    order_number text,
                    order_date timestamptz,
                    client_short_name text
                )
                """
            )
        )

    with fresh_db.connect() as conn:
        assert _orders_fingerprint(conn, "public.mintsoft_orders_new") == fp_before
        assert _orders_fingerprint(conn, "analytics.overview_order_line") == fp_before
        status_after = conn.execute(
            text(
                """
                SELECT UPPER(TRIM(s.status)), SUM(s.order_count)::int
                FROM analytics.overview_snapshot_run r
                JOIN analytics.overview_snapshot_status s ON s.snapshot_run_id = r.id
                GROUP BY 1 ORDER BY 1
                """
            )
        ).fetchall()
    assert status_after == status_before

    from services.operational_overview_hourly import load_hourly_inputs

    inputs = load_hourly_inputs(eng=fresh_db, now=datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc))
    assert len(inputs["raw_rows"]) == 2
    assert {r["status_name"] for r in inputs["raw_rows"]} == {"NEW", "DESPATCHED"}


def test_check_after_overview_layer_move_has_no_false_positives(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _apply(fresh_db, _OVERVIEW_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)

    migrate = _load_migrate()
    from qct.core.db.engine import get_engine, reset_engine_cache

    monkeypatch.setattr(migrate, "database_host", lambda url=None: "127.0.0.1")
    monkeypatch.setattr(
        migrate, "get_engine", lambda process="migrator": get_engine(process=process)
    )
    reset_engine_cache()

    assert migrate.main(["--check", "--confirm-host", "127.0.0.1"]) == 0
    out = capsys.readouterr().out
    assert "TABLE public.mintsoft_orders_new" not in out
    assert "TABLE public.operational_overview_snapshot_run" not in out
    missing_block = out.split("Faltan:")[1].split("Sobran")[0] if "Faltan:" in out else ""
    assert "mintsoft_orders_new" not in missing_block
    assert "operational_overview_snapshot_run" not in missing_block
    assert "overview_order_line" not in missing_block
    assert "overview_snapshot_run" not in missing_block
