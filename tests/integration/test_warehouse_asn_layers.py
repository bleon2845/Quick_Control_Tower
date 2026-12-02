"""Capas ASN: scripts 124–126, vistas y writers ETL (sin red)."""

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

_ASN_BASE: tuple[str, ...] = (
    "012_mintsoft_asn_list.sql",
    "013_mintsoft_asn_list_columns.sql",
    "014_mintsoft_asn_list_indexes.sql",
    "015_mintsoft_asn_analytics.sql",
)

_LAYER_SCRIPTS: tuple[str, ...] = (
    "124_ops_create_layer_schemas.sql",
    "125_warehouse_raw_mintsoft_asn.sql",
    "126_warehouse_move_asn_to_layers.sql",
)

pytestmark = pytest.mark.integration


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_asn_layers", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_scripts_124_to_126_apply_twice_on_empty_database(fresh_db: Engine) -> None:
    _apply(fresh_db, _LAYER_SCRIPTS)
    _apply(fresh_db, _LAYER_SCRIPTS)
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('raw.mintsoft_asn')")).scalar_one()
        assert conn.execute(text("SELECT to_regnamespace('raw')")).scalar_one()
        assert conn.execute(text("SELECT to_regnamespace('staging')")).scalar_one()
        assert conn.execute(text("SELECT to_regnamespace('analytics')")).scalar_one()
        assert conn.execute(text("SELECT to_regclass('staging.mintsoft_asn_line')")).scalar_one() is None
        assert conn.execute(text("SELECT to_regclass('public.mintsoft_asn_list')")).scalar_one() is None


def test_126_moves_rows_and_is_idempotent(fresh_db: Engine) -> None:
    _apply(fresh_db, _ASN_BASE)
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO mintsoft_asn_list (client_id, asn_id, asn_item_id, po_reference, row_payload)
                VALUES (1, 100, 0, 'PO-A', '{}'::jsonb)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO mintsoft_asn_analytics (
                    client_id, asn_id, asn_item_id, client_shortname, po_reference,
                    asn_status, analytics_row
                )
                VALUES (1, 100, 0, 'ACME', 'PO-A', 'BOOKED IN', '{}'::jsonb)
                """
            )
        )

    _apply(fresh_db, _LAYER_SCRIPTS)

    with fresh_db.connect() as conn:
        staging_n = conn.execute(
            text("SELECT count(*) FROM staging.mintsoft_asn_line")
        ).scalar_one()
        analytics_n = conn.execute(
            text("SELECT count(*) FROM analytics.asn_line")
        ).scalar_one()
        view_list = conn.execute(
            text("SELECT count(*) FROM public.mintsoft_asn_list")
        ).scalar_one()
        view_ana = conn.execute(
            text("SELECT count(*) FROM public.mintsoft_asn_analytics")
        ).scalar_one()
        list_kind = conn.execute(
            text(
                """
                SELECT c.relkind
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'mintsoft_asn_list'
                """
            )
        ).scalar_one()
        deps = conn.execute(
            text(
                """
                SELECT count(*)
                FROM pg_depend d
                JOIN pg_rewrite r ON r.oid = d.objid
                JOIN pg_class v ON v.oid = r.ev_class
                JOIN pg_namespace nv ON nv.oid = v.relnamespace
                WHERE nv.nspname = 'public'
                  AND v.relname IN ('mintsoft_asn_list', 'mintsoft_asn_analytics')
                  AND d.deptype = 'n'
                """
            )
        ).scalar_one()

    assert staging_n == 1
    assert analytics_n == 1
    assert view_list == staging_n
    assert view_ana == analytics_n
    assert list_kind == "v"
    assert deps >= 1

    _apply(fresh_db, ("126_warehouse_move_asn_to_layers.sql",))
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM staging.mintsoft_asn_line")).scalar_one()
            == 1
        )


def test_etl_writers_fill_raw_staging_analytics(fresh_db: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    _apply(fresh_db, _ASN_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    import services.etl.sync_mintsoft_asn as sync_asn
    import services.etl.mintsoft_asn_analytics_transform as transform

    monkeypatch.setattr(sync_asn, "engine", fresh_db)

    raw_payload = {
        "ID": 501,
        "POReference": "PO-501",
        "ClientShortName": "ACME",
        "BookedInDate": "2026-11-10T12:00:00",
        "EstimatedTimeToDock": "2026-11-10T08:00:00",
        "EstimatedDelivery": "2026-11-09T08:00:00",
        "ASNStatus": {"Name": "BOOKED IN", "ID": 1},
        "Items": [
            {
                "ID": 7,
                "SKU": "SKU-1",
                "Quantity": 2,
                "QuantityExpected": 2,
                "QuantityBooked": 2,
                "QuantityReceieved": 2,
            }
        ],
    }
    assert sync_asn.upsert_raw_mintsoft_asn([raw_payload], client_id=9) == 1

    from services.api.asn_list import build_asn_dataframes_from_asn_list

    frames = build_asn_dataframes_from_asn_list(
        [{**raw_payload, "_requested_client_id": 9}]
    )
    records = frames["asn_detail"].to_dict(orient="records")
    upserted, _skipped = sync_asn.upsert_asn_detail_rows(records, client_id=9)
    assert upserted >= 1

    inserted = transform.refresh_mintsoft_asn_analytics(fresh_db, verbose=False)
    assert inserted >= 1

    with fresh_db.connect() as conn:
        raw_n = conn.execute(text("SELECT count(*) FROM raw.mintsoft_asn")).scalar_one()
        staging_n = conn.execute(
            text("SELECT count(*) FROM staging.mintsoft_asn_line")
        ).scalar_one()
        analytics_n = conn.execute(
            text("SELECT count(*) FROM analytics.asn_line")
        ).scalar_one()
        ext = conn.execute(
            text("SELECT external_id FROM raw.mintsoft_asn")
        ).scalar_one()

    assert raw_n == 1
    assert staging_n >= 1
    assert ext == "501"
    assert analytics_n >= 1


def test_check_after_asn_layer_move_has_no_asn_false_positives(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _apply(fresh_db, _ASN_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)

    migrate = _load_migrate()
    from qct.core.db.engine import get_engine, reset_engine_cache

    monkeypatch.setattr(migrate, "database_host", lambda url=None: "127.0.0.1")
    monkeypatch.setattr(migrate, "get_engine", lambda process="migrator": get_engine(process=process))
    reset_engine_cache()

    assert migrate.main(["--check", "--confirm-host", "127.0.0.1"]) == 0
    out = capsys.readouterr().out
    assert "TABLE public.mintsoft_asn_list" not in out
    assert "TABLE public.mintsoft_asn_analytics" not in out
    # No debe listar como faltante la tabla ya movida ni como sobrante la vista.
    missing_block = out.split("Faltan:")[1].split("Sobran")[0] if "Faltan:" in out else ""
    assert "mintsoft_asn_list" not in missing_block
    assert "mintsoft_asn_analytics" not in missing_block
    assert "staging.mintsoft_asn_line" not in missing_block
    assert "analytics.asn_line" not in missing_block
