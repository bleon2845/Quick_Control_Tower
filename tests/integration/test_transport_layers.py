"""Capas Transport Primus/QuickApp: script 143, vistas, writers (sin red)."""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import reset_schema_guard_cache
from qct.modules.transport.infrastructure.schema_requirements import (
    ALL_TRANSPORT_REQUIREMENT_GROUPS,
    require_transport_relations,
)
from services.etl.schema_bootstrap import (
    ensure_primus_api_extract_schema,
    ensure_primus_api_schema,
    ensure_primus_open_closed_schema,
)
from services.finance_quickapp_quotes import ensure_quickapp_quotes_schema
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

_BASE: tuple[str, ...] = (
    "047_quickapp_quotes.sql",
    "062_primus_quotes.sql",
    "063_primus_shipments.sql",
    "074_primus_shipments_cost_quote_idx.sql",
    "064_primus_shipments_analytics.sql",
    "065_primus_shipments_analytics_brokerage.sql",
    "068_primus_api_extract.sql",
    "069_primus_shipments_open_closed.sql",
    "073_primus_etapa_entered_at.sql",
)

_LAYER: tuple[str, ...] = (
    "124_ops_create_layer_schemas.sql",
    "143_transport_move_primus_quickapp_to_layers.sql",
)

pytestmark = pytest.mark.integration


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_transport_layers", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _seed_rows(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO primus_quotes (
                    cost_quote_id, quote_number, quote_date, total, payload
                ) VALUES (1001, 'Q-1', '2026-12-01', 50, '{}'::jsonb)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO primus_shipments (
                    bol_id, bol_number, shipment_mode, payload, book_date_from, book_date_to
                ) VALUES (
                    2001, 'BOL-2001', 'LTL', '{"BOLId": 2001}'::jsonb,
                    '2026-12-01', '2026-12-08'
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO primus_api_extract (
                    extract_batch_id, bol_id, bol_number, payload
                ) VALUES ('batch-1', 2001, 'BOL-2001', '{"BOLId": 2001}'::jsonb)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO quickapp_quotes (
                    service_line, service_type, bl, quote_date, year, month, row_payload
                ) VALUES (
                    'FLORIDA LOCAL INLAND FREIGHT', 'DISTRIBUTION', 'DISTRIBUTION',
                    '2026-12-02', 2026, 12, '{}'::jsonb
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO primus_shipments_analytics (
                    bol_id, bol_number, shipment_mode, status, etapa, linea,
                    bill_to_amount, cost_amount, track_book_date
                ) VALUES (
                    2001, 'BOL-2001', 'LTL', 'OPEN', '1. Pending Booking', 'LTL',
                    100, 60, '2026-12-01'
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO primus_shipments_open (
                    bol_id, bol_number, last_status_internal, payload
                ) VALUES (2001, 'BOL-2001', 'BOOKED', '{"BOLId": 2001}'::jsonb)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO primus_shipments_closed (
                    bol_id, bol_number, closed_status, last_status_internal, payload
                ) VALUES (
                    2002, 'BOL-2002', 'INVOICED', 'INVOICED', '{"BOLId": 2002}'::jsonb
                )
                """
            )
        )


def test_script_143_apply_twice_on_empty_database(fresh_db: Engine) -> None:
    _apply(fresh_db, ("124_ops_create_layer_schemas.sql",))
    _apply(fresh_db, ("143_transport_move_primus_quickapp_to_layers.sql",))
    _apply(fresh_db, ("143_transport_move_primus_quickapp_to_layers.sql",))
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('staging.primus_shipment')")).scalar_one() is None
        assert conn.execute(text("SELECT to_regclass('transport.sync_meta')")).scalar_one() is None


def test_143_moves_rows_and_is_idempotent(fresh_db: Engine) -> None:
    _apply(fresh_db, _BASE)
    _seed_rows(fresh_db)
    _apply(fresh_db, _LAYER)

    checks = (
        ("staging.primus_quote", "public.primus_quotes", 1),
        ("staging.primus_shipment", "public.primus_shipments", 1),
        ("raw.primus_api_extract", "public.primus_api_extract", 1),
        ("staging.quickapp_quote", "public.quickapp_quotes", 1),
        ("analytics.shipment", "public.primus_shipments_analytics", 1),
        ("analytics.shipment_open", "public.primus_shipments_open", 1),
        ("analytics.shipment_closed", "public.primus_shipments_closed", 1),
        ("transport.sync_meta", "public.primus_brokerage_sync_meta", 1),
    )
    with fresh_db.connect() as conn:
        for layer, view, expected in checks:
            layer_n = conn.execute(text(f"SELECT count(*) FROM {layer}")).scalar_one()
            view_n = conn.execute(text(f"SELECT count(*) FROM {view}")).scalar_one()
            assert layer_n == expected
            assert view_n == layer_n
            kind = conn.execute(
                text(
                    """
                    SELECT c.relkind FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public' AND c.relname = :name
                    """
                ),
                {"name": view.split(".", 1)[1]},
            ).scalar_one()
            assert kind == "v"

    _apply(fresh_db, ("143_transport_move_primus_quickapp_to_layers.sql",))
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM staging.primus_shipment")).scalar_one() == 1
        )


def test_writers_fill_layer_tables(fresh_db: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    _apply(fresh_db, _BASE)
    _apply(fresh_db, _LAYER)
    reset_schema_guard_cache()

    import services.etl.sync_primus_quotes as sync_quotes
    import services.etl.sync_primus_shipments as sync_ship
    import services.etl.sync_quickapp_quotes as sync_qa
    import services.etl.primus_open_closed as open_closed
    import services.etl.primus_shipments_analytics_transform as transform

    monkeypatch.setattr(sync_quotes, "engine", fresh_db)
    monkeypatch.setattr(sync_ship, "engine", fresh_db)
    monkeypatch.setattr(sync_qa, "engine", fresh_db)
    monkeypatch.setattr(open_closed, "engine", fresh_db)
    monkeypatch.setattr(transform, "engine", fresh_db)

    day = date(2026, 12, 3)
    assert (
        sync_quotes.upsert_quotes(
            [
                {
                    "costQuoteId": 3001,
                    "quoteNumber": "Q-3001",
                    "date": "2026-12-03",
                    "total": 12.5,
                    "vendorInformation": {"name": "Carrier", "SCAC": "CARR"},
                }
            ],
            date_from=day,
            date_to=day,
        )
        == 1
    )

    booking = {
        "BOLId": 3002,
        "BOLNumber": "BOL-3002",
        "shipmentMode": "FTL",
        "trackingInformation": {
            "bookDate": "2026-12-03T10:00:00Z",
            "lastStatusInternal": "BOOKED",
        },
        "accountingInformation": {"costQuoteId": 3001},
        "vendor": {"name": "Carrier", "cost": 40},
        "shipper": {"name": "A", "city": "Miami", "state": "FL"},
        "consignee": {"name": "B", "city": "Orlando", "state": "FL"},
    }
    assert (
        sync_ship.upsert_shipments(
            [booking],
            book_date_from=day,
            book_date_to=day,
        )
        == 1
    )

    with fresh_db.begin() as conn:
        conn.execute(
            sync_qa._DELETE_PERIOD_SQL,
            {"year": 2026, "month": 12},
        )
        conn.execute(
            sync_qa._INSERT_SQL,
            [
                {
                    "service_line": "FLORIDA LOCAL INLAND FREIGHT",
                    "service_type": "LOCAL",
                    "bl": "LOCAL",
                    "quote_date": day,
                    "year": 2026,
                    "month": 12,
                    "row_payload": json.dumps({"id": 1}),
                }
            ],
        )

    stats = open_closed.apply_open_closed_partition([booking], eng=fresh_db)
    assert stats.get("open_upserted", 0) + stats.get("closed_upserted", 0) >= 1

    n = transform.refresh_all_primus_shipments_analytics(eng=fresh_db)
    assert n >= 1

    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM staging.primus_quote")).scalar_one() == 1
        )
        assert (
            conn.execute(text("SELECT count(*) FROM staging.primus_shipment")).scalar_one()
            == 1
        )
        assert (
            conn.execute(text("SELECT count(*) FROM staging.quickapp_quote")).scalar_one()
            == 1
        )
        assert conn.execute(text("SELECT count(*) FROM analytics.shipment")).scalar_one() >= 1
        assert (
            conn.execute(text("SELECT count(*) FROM analytics.shipment_open")).scalar_one()
            >= 1
        )
        assert (
            conn.execute(text("SELECT count(*) FROM transport.sync_meta")).scalar_one() == 1
        )


def test_brokerage_reads_same_via_views_after_move(fresh_db: Engine) -> None:
    _apply(fresh_db, _BASE)
    _seed_rows(fresh_db)
    _apply(fresh_db, _LAYER)
    reset_schema_guard_cache()

    with fresh_db.connect() as conn:
        analytics_n = conn.execute(
            text("SELECT count(*) FROM analytics.shipment WHERE bol_id = 2001")
        ).scalar_one()
        view_n = conn.execute(
            text("SELECT count(*) FROM public.primus_shipments_analytics WHERE bol_id = 2001")
        ).scalar_one()
        open_n = conn.execute(
            text("SELECT count(*) FROM analytics.shipment_open")
        ).scalar_one()
        view_open = conn.execute(
            text("SELECT count(*) FROM public.primus_shipments_open")
        ).scalar_one()
        quote_total = conn.execute(
            text("SELECT total FROM staging.primus_quote WHERE cost_quote_id = 1001")
        ).scalar_one()
        view_total = conn.execute(
            text("SELECT total FROM public.primus_quotes WHERE cost_quote_id = 1001")
        ).scalar_one()

    assert analytics_n == view_n == 1
    assert open_n == view_open == 1
    assert float(quote_total) == float(view_total) == 50.0

    # Lectura estilo dashboard
    df = None
    with fresh_db.connect() as conn:
        df = conn.execute(
            text(
                """
                SELECT bol_id, bill_to_amount, cost_amount, etapa, linea
                FROM analytics.shipment
                WHERE bol_id = 2001
                """
            )
        ).mappings().first()
    assert df is not None
    assert float(df["bill_to_amount"]) == 100.0


def test_ensures_pass_without_ddl_after_143(fresh_db: Engine) -> None:
    _apply(fresh_db, _BASE)
    _apply(fresh_db, _LAYER)
    reset_schema_guard_cache()
    ensure_primus_api_schema(fresh_db)
    ensure_primus_api_extract_schema(fresh_db)
    ensure_primus_open_closed_schema(fresh_db)
    ensure_quickapp_quotes_schema(fresh_db)
    for group in ALL_TRANSPORT_REQUIREMENT_GROUPS:
        require_transport_relations(fresh_db, group)


def test_check_after_transport_layer_move(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _apply(fresh_db, _BASE)
    _apply(fresh_db, _LAYER)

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
    missing_lines = {line.strip(" -") for line in missing_block.splitlines() if line.strip()}
    for name in (
        "TABLE public.primus_shipments",
        "TABLE public.primus_quotes",
        "TABLE public.quickapp_quotes",
        "TABLE public.primus_api_extract",
        "TABLE public.primus_shipments_analytics",
        "TABLE public.primus_shipments_open",
        "TABLE public.primus_shipments_closed",
        "TABLE public.primus_brokerage_sync_meta",
        "TABLE staging.primus_shipment",
        "TABLE analytics.shipment",
        "TABLE transport.sync_meta",
        "TABLE raw.primus_api_extract",
    ):
        assert name not in missing_lines
