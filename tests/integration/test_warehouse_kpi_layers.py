"""Capas KPI: script 130, vistas, writers mensuales y novedades (sin red)."""

from __future__ import annotations

import importlib.util
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import reset_schema_guard_cache
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

_KPI_BASE: tuple[str, ...] = (
    "051_outbound_monthly_kpi_layers.sql",
    "053_inbound_monthly_kpi_layers.sql",
    "059_outbound_monthly_ontime_overrides.sql",
    "077_kpi_in_full.sql",
    "078_kpi_in_full_order.sql",
    "079_kpi_in_full_despatch_date.sql",
    "109_kpi_on_time.sql",
)

_LAYER_SCRIPTS: tuple[str, ...] = (
    "124_ops_create_layer_schemas.sql",
    "130_warehouse_move_kpi_layers.sql",
)

pytestmark = pytest.mark.integration


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _load_migrate():
    path = _ROOT / "scripts" / "migrate.py"
    spec = importlib.util.spec_from_file_location("qct_migrate_kpi_layers", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _seed_kpi_rows(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO inbound_monthly_kpi_archive (
                    client_shortname, month_start, type, quantity_expected, quantity_received
                ) VALUES ('ACME', '2026-01-01', 'PO', 10, 9)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO outbound_monthly_ontime_recent (
                    client_shortname, month_start, total_orders, on_time_orders, late_orders
                ) VALUES ('ACME', '2026-02-01', 5, 4, 1)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO outbound_monthly_ontime_overrides (month_start, force_on_time_pct, notes)
                VALUES ('2026-02-01', 100.0, 'test')
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO kpi_in_full_novedad (
                    order_number, sku, customer, issue_type, status, source
                ) VALUES ('ORD-1', 'SKU-1', 'ACME', 'SHORTAGE', 'OPEN', 'manual')
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO kpi_on_time_novedad (
                    stream, order_number, customer, status, source
                ) VALUES ('outbound', 'ORD-9', 'ACME', 'OPEN', 'manual')
                """
            )
        )


def _ensure_source_analytics(engine: Engine) -> None:
    """Tablas mínimas para refresh de capas (sin red)."""
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS analytics"))
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS analytics.asn_line (
                    client_shortname text,
                    booked_in_date timestamptz,
                    type text,
                    quantity_expected numeric,
                    quantity_booked numeric,
                    asn_id integer,
                    on_time text
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS analytics.order_line (
                    client_shortname text,
                    despatch_date timestamptz,
                    order_status_name text,
                    order_number text,
                    item_quantity numeric,
                    ontime text
                )
                """
            )
        )
        conn.execute(text("TRUNCATE analytics.asn_line, analytics.order_line"))
        conn.execute(
            text(
                """
                INSERT INTO analytics.asn_line (
                    client_shortname, booked_in_date, type,
                    quantity_expected, quantity_booked, asn_id, on_time
                ) VALUES
                    ('ACME', '2026-11-15T12:00:00Z', 'PO', 8, 8, 101, 'ON TIME'),
                    ('ACME', '2026-11-16T12:00:00Z', 'PO', 2, 1, 102, 'LATE')
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO analytics.order_line (
                    client_shortname, despatch_date, order_status_name,
                    order_number, item_quantity, ontime
                ) VALUES
                    ('ACME', '2026-11-20T15:00:00Z', 'DESPATCHED', 'O-1', 3, 'ON TIME'),
                    ('ACME', '2026-11-21T15:00:00Z', 'DESPATCHED', 'O-2', 1, 'LATE')
                """
            )
        )


def test_script_130_applies_twice_on_empty_database(fresh_db: Engine) -> None:
    _apply(fresh_db, _LAYER_SCRIPTS)
    _apply(fresh_db, _LAYER_SCRIPTS)
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regnamespace('analytics')")).scalar_one()
        assert conn.execute(text("SELECT to_regnamespace('warehouse')")).scalar_one()
        assert (
            conn.execute(
                text("SELECT to_regclass('analytics.inbound_monthly_kpi_archive')")
            ).scalar_one()
            is None
        )


def test_130_moves_rows_views_and_is_idempotent(fresh_db: Engine) -> None:
    _apply(fresh_db, _KPI_BASE)
    _seed_kpi_rows(fresh_db)

    with fresh_db.connect() as conn:
        before_in = conn.execute(
            text("SELECT count(*) FROM inbound_monthly_kpi_archive")
        ).scalar_one()
        before_out = conn.execute(
            text("SELECT count(*) FROM outbound_monthly_ontime_recent")
        ).scalar_one()
        before_issue = conn.execute(text("SELECT count(*) FROM kpi_in_full_novedad")).scalar_one()
        before_order_view = conn.execute(text("SELECT count(*) FROM kpi_in_full_order")).scalar_one()
        before_ontime = conn.execute(text("SELECT count(*) FROM kpi_on_time_novedad")).scalar_one()

    _apply(fresh_db, _LAYER_SCRIPTS)

    with fresh_db.connect() as conn:
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.inbound_monthly_kpi_archive")
            ).scalar_one()
            == before_in
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM public.inbound_monthly_kpi_archive")
            ).scalar_one()
            == before_in
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.outbound_monthly_ontime_recent")
            ).scalar_one()
            == before_out
        )
        assert (
            conn.execute(text("SELECT count(*) FROM warehouse.in_full_issue")).scalar_one()
            == before_issue
        )
        assert (
            conn.execute(text("SELECT count(*) FROM warehouse.in_full_order")).scalar_one()
            == before_order_view
        )
        assert (
            conn.execute(text("SELECT count(*) FROM public.kpi_in_full_order")).scalar_one()
            == before_order_view
        )
        assert (
            conn.execute(text("SELECT count(*) FROM warehouse.on_time_issue")).scalar_one()
            == before_ontime
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM warehouse.outbound_ontime_override")
            ).scalar_one()
            == 1
        )

        kinds = dict(
            conn.execute(
                text(
                    """
                    SELECT c.relname, c.relkind
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname IN (
                        'inbound_monthly_kpi_archive',
                        'kpi_in_full_novedad',
                        'kpi_in_full_order',
                        'kpi_on_time_novedad',
                        'outbound_monthly_ontime_overrides'
                      )
                    """
                )
            ).fetchall()
        )
        assert kinds["kpi_in_full_order"] == "v"
        assert kinds["kpi_in_full_novedad"] == "v"
        assert kinds["inbound_monthly_kpi_archive"] == "v"

    _apply(fresh_db, ("130_warehouse_move_kpi_layers.sql",))
    with fresh_db.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM warehouse.in_full_issue")).scalar_one()
            == before_issue
        )


def test_refresh_monthly_layers_and_override(fresh_db: Engine) -> None:
    _apply(fresh_db, _KPI_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    _ensure_source_analytics(fresh_db)
    reset_schema_guard_cache()

    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO warehouse.outbound_ontime_override (month_start, force_on_time_pct, notes)
                VALUES ('2026-11-01', 100.0, 'force')
                ON CONFLICT (month_start) DO UPDATE SET force_on_time_pct = 100.0
                """
            )
        )

    from services.inbound_monthly_kpi_layers import refresh_inbound_monthly_layers
    from services.outbound_monthly_kpi_layers import refresh_outbound_monthly_layers

    run_at = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    inbound = refresh_inbound_monthly_layers(eng=fresh_db, verbose=False, run_at=run_at)
    outbound = refresh_outbound_monthly_layers(eng=fresh_db, verbose=False, run_at=run_at)
    assert inbound.get("skipped") is not True
    assert outbound.get("skipped") is not True

    with fresh_db.connect() as conn:
        assert (
            conn.execute(
                text("SELECT count(*) FROM analytics.inbound_monthly_kpi_recent")
            ).scalar_one()
            >= 1
            or conn.execute(
                text("SELECT count(*) FROM analytics.inbound_monthly_kpi_archive")
            ).scalar_one()
            >= 1
        )
        nov = conn.execute(
            text(
                """
                SELECT on_time_orders, late_orders
                FROM analytics.outbound_monthly_ontime_recent
                WHERE month_start = '2026-11-01' AND client_shortname = 'ACME'
                """
            )
        ).fetchone()
        # override fuerza 100% on-time en recent/archive si hay filas
        if nov is not None:
            assert int(nov[1] or 0) == 0


def test_in_full_and_on_time_writers(fresh_db: Engine) -> None:
    _apply(fresh_db, _KPI_BASE)
    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    from services.kpi_in_full import (
        delete_in_full_records,
        patch_in_full_records,
        upsert_in_full_records,
    )
    from services.kpi_on_time import (
        delete_on_time_records,
        patch_on_time_records,
        upsert_on_time_records,
    )

    upsert_in_full_records(
        [
            {
                "order_number": "ORD-A",
                "sku": "S1",
                "customer": "ACME",
                "report_date": date(2026, 11, 1),
                "order_date": None,
                "despatch_date": None,
                "resolution_date": None,
                "issue_type": "SHORTAGE",
                "responsible": "",
                "qty": 1,
                "cost": None,
                "status": "OPEN",
                "comments": "",
            }
        ],
        source="manual",
        actor="test",
        eng=fresh_db,
    )
    patch_in_full_records(
        [("ORD-A", "S1")],
        {"status": "APPROVED"},
        actor="test",
        eng=fresh_db,
    )
    with fresh_db.connect() as conn:
        status = conn.execute(
            text("SELECT status FROM warehouse.in_full_issue WHERE order_number = 'ORD-A'")
        ).scalar_one()
    assert status == "APPROVED"
    delete_in_full_records([("ORD-A", "S1")], eng=fresh_db)
    with fresh_db.connect() as conn:
        assert (
            conn.execute(
                text("SELECT count(*) FROM warehouse.in_full_issue WHERE order_number = 'ORD-A'")
            ).scalar_one()
            == 0
        )

    upsert_on_time_records(
        [
            {
                "order_number": "OT-1",
                "customer": "ACME",
                "report_date": None,
                "order_date": None,
                "event_date": None,
                "resolution_date": None,
                "issue_type": "",
                "responsible": "",
                "status": "OPEN",
                "comments": "",
            }
        ],
        stream="outbound",
        source="manual",
        actor="test",
        eng=fresh_db,
    )
    patch_on_time_records(
        ["OT-1"],
        {"status": "CLOSED"},
        stream="outbound",
        actor="test",
        eng=fresh_db,
    )
    with fresh_db.connect() as conn:
        assert (
            conn.execute(
                text(
                    "SELECT status FROM warehouse.on_time_issue "
                    "WHERE stream = 'outbound' AND order_number = 'OT-1'"
                )
            ).scalar_one()
            == "CLOSED"
        )
    delete_on_time_records(["OT-1"], stream="outbound", eng=fresh_db)


def test_kpi_readers_fingerprint_before_and_after(fresh_db: Engine) -> None:
    _apply(fresh_db, _KPI_BASE)
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO inbound_monthly_kpi_archive (
                    client_shortname, month_start, type, quantity_expected, quantity_received
                ) VALUES ('ACME', '2026-03-01', 'PO', 4, 3)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO inbound_monthly_ontime_archive (
                    client_shortname, month_start, type, total_orders, on_time_orders, late_orders
                ) VALUES ('ACME', '2026-03-01', 'PO', 2, 1, 1)
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO outbound_monthly_ontime_archive (
                    client_shortname, month_start, total_orders, on_time_orders, late_orders
                ) VALUES ('ACME', '2026-03-01', 3, 2, 1)
                """
            )
        )

    # Antes del move: leer vía public (código viejo = SQL directo)
    with fresh_db.connect() as conn:
        before_in = conn.execute(
            text(
                """
                SELECT month_start, SUM(quantity_expected), SUM(quantity_received)
                FROM inbound_monthly_kpi_archive
                GROUP BY 1 ORDER BY 1
                """
            )
        ).fetchall()
        before_out = conn.execute(
            text(
                """
                SELECT month_start, SUM(total_orders), SUM(on_time_orders)
                FROM outbound_monthly_ontime_archive
                GROUP BY 1 ORDER BY 1
                """
            )
        ).fetchall()

    _apply(fresh_db, _LAYER_SCRIPTS)
    reset_schema_guard_cache()

    from services.kpi_mv import (
        fetch_inbound_expected_received_mv,
        fetch_inbound_orders_ontime_mv,
        fetch_outbound_monthly_despatch_mv,
    )

    inbound = fetch_inbound_expected_received_mv(eng=fresh_db, client="ACME")
    assert inbound is not None and len(inbound) >= 1
    assert inbound[0]["expected"] == 4.0
    assert inbound[0]["received"] == 3.0

    ontime = fetch_inbound_orders_ontime_mv(eng=fresh_db, client="ACME")
    assert ontime is not None and ontime[0]["totalOrders"] == 2

    outbound = fetch_outbound_monthly_despatch_mv(eng=fresh_db, client="ACME")
    assert outbound is not None and outbound[0]["totalOrders"] == 3

    with fresh_db.connect() as conn:
        after_in = conn.execute(
            text(
                """
                SELECT month_start, SUM(quantity_expected), SUM(quantity_received)
                FROM public.inbound_monthly_kpi_archive
                GROUP BY 1 ORDER BY 1
                """
            )
        ).fetchall()
        after_out = conn.execute(
            text(
                """
                SELECT month_start, SUM(total_orders), SUM(on_time_orders)
                FROM public.outbound_monthly_ontime_archive
                GROUP BY 1 ORDER BY 1
                """
            )
        ).fetchall()
    assert after_in == before_in
    assert after_out == before_out


def test_check_after_kpi_layer_move_has_no_false_positives(
    fresh_db: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _apply(fresh_db, _KPI_BASE)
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
    assert "TABLE public.inbound_monthly_kpi_archive" not in out
    assert "TABLE public.kpi_in_full_novedad" not in out
    missing_block = out.split("Faltan:")[1].split("Sobran")[0] if "Faltan:" in out else ""
    assert "inbound_monthly_kpi_archive" not in missing_block
    assert "kpi_in_full_novedad" not in missing_block
    assert "in_full_issue" not in missing_block
    assert "outbound_ontime_override" not in missing_block
