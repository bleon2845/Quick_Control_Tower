"""Escritores Transport no deben INSERT/UPDATE/DELETE/TRUNCATE sobre nombres viejos (vistas)."""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]

_OLD_NAMES = (
    "primus_api_extract",
    "primus_shipments",
    "primus_quotes",
    "quickapp_quotes",
    "primus_shipments_analytics",
    "primus_shipments_open",
    "primus_shipments_closed",
    "primus_brokerage_sync_meta",
)

_WRITE_OLD = re.compile(
    r"(?is)\b(?:TRUNCATE\s+TABLE|DELETE\s+FROM|INSERT\s+INTO|UPDATE)\s+"
    r"(?:public\.)?(?:" + "|".join(_OLD_NAMES) + r")\b"
)

_WRITER_FILES = (
    "services/etl/sync_primus_quotes.py",
    "services/etl/sync_primus_shipments.py",
    "services/etl/sync_primus_api_extract.py",
    "services/etl/sync_quickapp_quotes.py",
    "services/etl/primus_open_closed.py",
    "services/etl/primus_shipments_analytics_transform.py",
)


def test_transport_writers_use_layer_qualified_names() -> None:
    sync_quotes = (_ROOT / "services/etl/sync_primus_quotes.py").read_text(encoding="utf-8")
    sync_ship = (_ROOT / "services/etl/sync_primus_shipments.py").read_text(encoding="utf-8")
    sync_extract = (_ROOT / "services/etl/sync_primus_api_extract.py").read_text(encoding="utf-8")
    sync_qa = (_ROOT / "services/etl/sync_quickapp_quotes.py").read_text(encoding="utf-8")
    open_closed = (_ROOT / "services/etl/primus_open_closed.py").read_text(encoding="utf-8")
    transform = (_ROOT / "services/etl/primus_shipments_analytics_transform.py").read_text(
        encoding="utf-8"
    )

    assert "INSERT INTO staging.primus_quote" in sync_quotes
    assert "INSERT INTO staging.primus_shipment" in sync_ship
    assert "INSERT INTO raw.primus_api_extract" in sync_extract
    assert "DELETE FROM staging.quickapp_quote" in sync_qa
    assert "INSERT INTO staging.quickapp_quote" in sync_qa
    assert "INSERT INTO analytics.shipment_open" in open_closed
    assert "INSERT INTO analytics.shipment_closed" in open_closed
    assert "DELETE FROM analytics.shipment_open" in open_closed
    assert "INSERT INTO analytics.shipment" in transform
    assert "INSERT INTO transport.sync_meta" in transform

    for rel in _WRITER_FILES:
        src = (_ROOT / rel).read_text(encoding="utf-8")
        assert _WRITE_OLD.search(src) is None, rel


def test_transport_ensures_have_no_runtime_ddl() -> None:
    bootstrap = (_ROOT / "services/etl/schema_bootstrap.py").read_text(encoding="utf-8")
    quotes = (_ROOT / "services/finance_quickapp_quotes.py").read_text(encoding="utf-8")
    transform = (_ROOT / "services/etl/primus_shipments_analytics_transform.py").read_text(
        encoding="utf-8"
    )

    # Las ensures Primus/QuickApp ya no leen scripts ni ALTER.
    assert "062_primus_quotes.sql" not in bootstrap
    assert "068_primus_api_extract.sql" not in bootstrap
    assert "069_primus_shipments_open_closed.sql" not in bootstrap
    assert "require_transport_relations" in bootstrap
    assert "ALTER TABLE quickapp_quotes" not in quotes
    assert "047_quickapp_quotes.sql" not in quotes
    assert "require_transport_relations" in quotes
    assert "064_primus_shipments_analytics.sql" not in transform
    assert "073_primus_etapa_entered_at.sql" not in transform
    assert "PRIMUS_SHIPMENTS_ANALYTICS" in transform
