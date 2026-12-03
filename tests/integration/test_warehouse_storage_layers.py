"""Capas Storage: scripts 131–132, vistas, writers (sin red)."""

from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import reset_schema_guard_cache
from services.finance_warehouse_schema import ensure_warehouse_billing_schema
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

_STORAGE_BASE: tuple[str, ...] = (
    "015_mintsoft_asn_analytics.sql",
    "085_warehouse_billing.sql",
    "087_warehouse_storage.sql",
    "088_warehouse_storage_etl_date.sql",
    "089_warehouse_location.sql",
    "119_finance_warehouse_storage_etl_pk.sql",
)

_LAYER_SCRIPTS: tuple[str, ...] = (
    "124_ops_create_layer_schemas.sql",
    "125_warehouse_raw_mintsoft_asn.sql",
    "126_warehouse_move_asn_to_layers.sql",
    "131_warehouse_raw_mintsoft_location.sql",
    "132_warehouse_move_storage.sql",
)

pytestmark = pytest.mark.integration


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_storage_layers", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _seed_storage_rows(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO warehouse_location (
                    warehouse_id, mintsoft_id, name, captured_at
                ) VALUES (3, 101, 'A-01-A1', now())
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO warehouse_storage_location (
                    etl_date, analysis_year, analysis_month, client_id, client_shortname,
                    warehouse, location, location_type, type, product_in_location_id,
                    sku, product_name, quantity, pallet_sizes, occupancy_pct,
                    qty_pallets, captured_at
                ) VALUES (
                    '2026-12-01', 2026, 12, 9, 'ACME',
                    'WH1', 'A-01-A1', 'RACK', 'Allocation', 501,
                    'SKU-1', 'Widget', 10, '10', 100.0,
                    1.0, now()
                )
                """
            )
        )


def test_scripts_131_to_132_apply_twice_on_empty_database(fresh_db: Engine) -> None:
    _apply(fresh_db, ("124_ops_create_layer_schemas.sql",))
    _apply(
        fresh_db,
        ("131_warehouse_raw_mintsoft_location.sql", "132_warehouse_move_storage.sql"),
    )
    _apply(
        fresh_db,
        ("131_warehouse_raw_mintsoft_location.sql", "132_warehouse_move_storage.sql"),
    )
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('raw.mintsoft_location')")).scalar_one()
        assert conn.execute(text("SELECT to_regclass('warehouse.location')")).scalar_one() is None
        assert (
            conn.execute(
                text("SELECT to_regclass('analytics.storage_location_snapshot')")
            ).scalar_one()
            is None
        )


def test_132_moves_rows_and_is_idempotent(fresh_db: Engine) -> None:
    _apply(fresh_db, _STORAGE_BASE)
    _seed_storage_rows(fresh_db)
    _apply(fresh_db, _LAYER_SCRIPTS)

    with fresh_db.connect() as conn:
        loc_n = conn.execute(text("SELECT count(*) FROM warehouse.location")).scalar_one()
        snap_n = conn.execute(
            text("SELECT count(*) FROM analytics.storage_location_snapshot")
        ).scalar_one()
        view_loc = conn.execute(
            text("SELECT count(*) FROM public.warehouse_location")
        ).scalar_one()
        view_snap = conn.execute(
            text("SELECT count(*) FROM public.warehouse_storage_location")
        ).scalar_one()
        loc_kind = conn.execute(
            text(
                """
                SELECT c.relkind FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'warehouse_location'
                """
            )
        ).scalar_one()
        snap_kind = conn.execute(
            text(
                """
                SELECT c.relkind FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'warehouse_storage_location'
                """
            )
        ).scalar_one()

    assert loc_n == 1
    assert snap_n == 1
    assert view_loc == loc_n
    assert view_snap == snap_n
    assert loc_kind == "v"
    assert snap_kind == "v"

    _apply(fresh_db, ("132_warehouse_move_storage.sql",))
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM warehouse.location")).scalar_one() == 1
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.storage_location_snapshot")
            ).scalar_one()
            == 1
        )


def test_location_store_writes_raw_and_warehouse(fresh_db: Engine) -> None:
    _apply(fresh_db, _STORAGE_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    from services.warehouse_location_store import replace_warehouse_locations

    rows = [
        {
            "ID": 201,
            "Name": "A-02-B1",
            "LocationName": "A-02-B1",
            "SimpleLocationName": "A02B1",
            "LocationTypeId": 1,
            "PickSequence": 10,
            "LastUpdated": "2026-12-01T12:00:00Z",
            "LastUpdatedByUser": "tester",
        }
    ]
    result = replace_warehouse_locations(rows, warehouse_id=3, eng=fresh_db)
    assert result["locationCount"] == 1

    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM raw.mintsoft_location")).scalar_one() == 1
        assert (
            conn.execute(text("SELECT external_id FROM raw.mintsoft_location")).scalar_one()
            == "3:201"
        )
        assert conn.execute(text("SELECT count(*) FROM warehouse.location")).scalar_one() == 1
        assert (
            conn.execute(
                text("SELECT name FROM warehouse.location WHERE mintsoft_id = 201")
            ).scalar_one()
            == "A-02-B1"
        )


def test_storage_snapshot_writer(fresh_db: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    _apply(fresh_db, _STORAGE_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    import services.finance_warehouse_storage as storage

    monkeypatch.setattr(storage, "_active_clients", lambda eng=None: [(9, "ACME")])
    monkeypatch.setattr(storage, "engine", fresh_db)
    monkeypatch.setattr(
        "services.api.product_list.fetch_products_for_client",
        lambda cid: [],
    )
    monkeypatch.setattr(
        "services.api.products_in_location.fetch_products_in_location",
        lambda cid: [
            {
                "Client": "ACME",
                "Warehouse": "WH1",
                "Location": "A-01-A1",
                "LocationType": "RACK",
                "Type": "Allocation",
                "ProductInLocationId": 702,
                "ProductSKU": "SKU-2",
                "ProductName": "Gadget",
                "Quantity": 3,
            }
        ],
    )

    result = storage.refresh_warehouse_storage_snapshot(
        etl_date=date(2026, 12, 2),
        eng=fresh_db,
        verbose=False,
    )
    assert result["saved"] == 1
    with fresh_db.connect() as conn:
        n = conn.execute(
            text(
                """
                SELECT count(*) FROM analytics.storage_location_snapshot
                WHERE etl_date = '2026-12-02' AND client_id = 9
                """
            )
        ).scalar_one()
        assert n == 1
        sku = conn.execute(
            text(
                """
                SELECT sku FROM analytics.storage_location_snapshot
                WHERE product_in_location_id = 702
                """
            )
        ).scalar_one()
        assert sku == "SKU-2"


def test_occupancy_and_billing_same_via_views_after_move(fresh_db: Engine) -> None:
    _apply(fresh_db, _STORAGE_BASE)
    _seed_storage_rows(fresh_db)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    with fresh_db.begin() as conn:
        # Ensure catalog+snapshot align for occupancy after move
        pass

    from services.finance_warehouse_storage import _load_storage_snapshot_df
    from services.warehouse_storage_occupancy import load_storage_occupancy

    occ = load_storage_occupancy(warehouse_id=3, eng=fresh_db)
    bill = _load_storage_snapshot_df(2026, 12, eng=fresh_db)

    with fresh_db.connect() as conn:
        view_names = [
            str(r[0])
            for r in conn.execute(
                text("SELECT name FROM public.warehouse_location WHERE warehouse_id = 3")
            ).fetchall()
        ]
        view_snap = conn.execute(
            text(
                """
                SELECT count(*) FROM public.warehouse_storage_location
                WHERE etl_date = '2026-12-01'
                """
            )
        ).scalar_one()
        layer_snap = conn.execute(
            text(
                """
                SELECT count(*) FROM analytics.storage_location_snapshot
                WHERE etl_date = '2026-12-01'
                """
            )
        ).scalar_one()

    assert occ["occupiedCount"] == 1
    assert occ["rackCount"] == 1
    assert len(bill) == 1
    assert bill.iloc[0]["sku"] == "SKU-1"
    assert view_names == ["A-01-A1"]
    assert view_snap == layer_snap == 1


def test_ensure_billing_schema_after_132(fresh_db: Engine) -> None:
    _apply(fresh_db, _STORAGE_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()
    ensure_warehouse_billing_schema(fresh_db)


def test_check_after_storage_layer_move(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _apply(fresh_db, _STORAGE_BASE)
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
    missing_block = out.split("Faltan:")[1].split("Sobran")[0] if "Faltan:" in out else ""
    assert "TABLE public.warehouse_location" not in missing_block
    assert "TABLE public.warehouse_storage_location" not in missing_block
    assert "warehouse.location" not in missing_block
    assert "analytics.storage_location_snapshot" not in missing_block
    assert "raw.mintsoft_location" not in missing_block
