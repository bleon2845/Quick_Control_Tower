"""Capas orders: scripts 127–128, vistas y writers ETL (sin red)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import reset_schema_guard_cache
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

_ORDERS_BASE: tuple[str, ...] = (
    "016_mintsoft_orders_list.sql",
    "017_mintsoft_orders_list_indexes.sql",
    "018_mintsoft_orders_namevalues_list.sql",
    "019_mintsoft_orders_analytics.sql",
    "070_mintsoft_orders_analytics_numberofparcels.sql",
)

_LAYER_SCRIPTS: tuple[str, ...] = (
    "124_ops_create_layer_schemas.sql",
    "127_warehouse_raw_mintsoft_order.sql",
    "128_warehouse_move_orders_to_layers.sql",
)

pytestmark = pytest.mark.integration


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_orders_layers", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_scripts_127_to_128_apply_twice_on_empty_database(fresh_db: Engine) -> None:
    _apply(fresh_db, ("124_ops_create_layer_schemas.sql",))
    _apply(fresh_db, ("127_warehouse_raw_mintsoft_order.sql", "128_warehouse_move_orders_to_layers.sql"))
    _apply(fresh_db, ("127_warehouse_raw_mintsoft_order.sql", "128_warehouse_move_orders_to_layers.sql"))
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('raw.mintsoft_order')")).scalar_one()
        assert conn.execute(text("SELECT to_regclass('staging.mintsoft_order_line')")).scalar_one() is None


def test_128_moves_rows_and_is_idempotent(fresh_db: Engine) -> None:
    _apply(fresh_db, _ORDERS_BASE)
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO mintsoft_orders_list (
                    client_id, order_id, order_item_id, order_number, row_payload
                )
                VALUES (1, 200, 0, 'ORD-200', '{}'::jsonb)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO mintsoft_orders_namevalues_list (
                    client_id, order_id, namevalues_payload
                )
                VALUES (1, 200, '[]'::jsonb)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO mintsoft_orders_analytics (
                    client_id, order_id, order_item_id, client_shortname,
                    order_number, analytics_row
                )
                VALUES (1, 200, 0, 'ACME', 'ORD-200', '{}'::jsonb)
                """
            )
        )

    _apply(fresh_db, _LAYER_SCRIPTS)

    with fresh_db.connect() as conn:
        staging_n = conn.execute(
            text("SELECT count(*) FROM staging.mintsoft_order_line")
        ).scalar_one()
        nv_n = conn.execute(
            text("SELECT count(*) FROM staging.mintsoft_order_namevalue")
        ).scalar_one()
        analytics_n = conn.execute(
            text("SELECT count(*) FROM analytics.order_line")
        ).scalar_one()
        view_list = conn.execute(
            text("SELECT count(*) FROM public.mintsoft_orders_list")
        ).scalar_one()
        view_nv = conn.execute(
            text("SELECT count(*) FROM public.mintsoft_orders_namevalues_list")
        ).scalar_one()
        view_ana = conn.execute(
            text("SELECT count(*) FROM public.mintsoft_orders_analytics")
        ).scalar_one()
        list_kind = conn.execute(
            text(
                """
                SELECT c.relkind FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'mintsoft_orders_list'
                """
            )
        ).scalar_one()

    assert staging_n == 1
    assert nv_n == 1
    assert analytics_n == 1
    assert view_list == staging_n
    assert view_nv == nv_n
    assert view_ana == analytics_n
    assert list_kind == "v"

    _apply(fresh_db, ("128_warehouse_move_orders_to_layers.sql",))
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM staging.mintsoft_order_line")).scalar_one()
            == 1
        )


def test_etl_writers_fill_raw_staging_analytics(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _apply(fresh_db, _ORDERS_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    import services.etl.sync_mintsoft_orders as sync_orders
    import services.etl.mintsoft_orders_analytics_transform as transform

    monkeypatch.setattr(sync_orders, "engine", fresh_db)

    raw_order = {
        "ID": 301,
        "OrderNumber": "ORD-301",
        "ClientId": 9,
        "_requested_client_id": 9,
        "OrderStatusId": 4,
        "DespatchDate": "2026-11-20T15:00:00Z",
        "OrderDate": "2026-11-19T10:00:00Z",
        "ClientShortName": "ACME",
        "OrderItems": [
            {"ID": 1, "SKU": "SKU-1", "Quantity": 3, "ProductId": 11},
        ],
            "OrderNameValues": [{"Name": "X", "Value": "1"}],
        }
    assert sync_orders.upsert_raw_mintsoft_order([raw_order]) == 1

    from services.api.orders_list import build_orders_dataframes_from_order_list

    frames = build_orders_dataframes_from_order_list([raw_order])
    records = frames["orders_detail"].to_dict(orient="records")
    assert (
        sync_orders.upsert_order_detail_rows(
            records, client_shortname_lookup={9: "ACME"}
        )
        >= 1
    )
    assert sync_orders.upsert_order_namevalue_rows(frames["order_namevalues"]) >= 1

    inserted = transform.refresh_mintsoft_orders_analytics(
        fresh_db, verbose=False, refresh_all=True
    )
    assert inserted >= 0

    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM raw.mintsoft_order")).scalar_one() == 1
        assert (
            conn.execute(text("SELECT count(*) FROM staging.mintsoft_order_line")).scalar_one()
            >= 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM staging.mintsoft_order_namevalue")
            ).scalar_one()
            >= 1
        )
        assert conn.execute(text("SELECT external_id FROM raw.mintsoft_order")).scalar_one() == "301"


def test_orders_new_exclusion_reads_staging_after_move(fresh_db: Engine) -> None:
    _apply(fresh_db, _ORDERS_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO staging.mintsoft_order_line (
                    client_id, order_id, order_item_id, order_number, row_payload
                )
                VALUES (5, 99, 0, 'ORD-99', '{}'::jsonb)
                """
            )
        )

    from services.etl.sync_mintsoft_orders_new import load_orders_list_order_keys

    keys = load_orders_list_order_keys([5], eng=fresh_db)
    assert (5, 99) in keys


def test_check_after_orders_layer_move_has_no_orders_false_positives(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _apply(fresh_db, _ORDERS_BASE)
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
    assert "TABLE public.mintsoft_orders_list" not in out
    assert "TABLE public.mintsoft_orders_analytics" not in out
    assert "TABLE public.mintsoft_orders_namevalues_list" not in out
    missing_block = out.split("Faltan:")[1].split("Sobran")[0] if "Faltan:" in out else ""
    assert "mintsoft_orders_list" not in missing_block
    assert "mintsoft_orders_namevalues_list" not in missing_block
    assert "mintsoft_orders_analytics" not in missing_block
    assert "staging.mintsoft_order_line" not in missing_block
    assert "staging.mintsoft_order_namevalue" not in missing_block
    assert "analytics.order_line" not in missing_block
    assert "raw.mintsoft_order" not in missing_block
