"""Escritores Overview no deben TRUNCATE/DELETE/INSERT sobre nombres viejos (vistas)."""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]

_WRITE_OLD = re.compile(
    r"(?is)\b(?:TRUNCATE\s+TABLE|DELETE\s+FROM|INSERT\s+INTO)\s+"
    r"(?:public\.)?(?:mintsoft_orders_new|operational_overview_snapshot_(?:run|section|order|status))\b"
)


def test_sync_orders_new_writes_only_analytics_overview_order_line() -> None:
    src = (_ROOT / "services/etl/sync_mintsoft_orders_new.py").read_text(encoding="utf-8")
    assert "TRUNCATE TABLE analytics.overview_order_line" in src
    assert "DELETE FROM analytics.overview_order_line" in src
    assert "INSERT INTO analytics.overview_order_line" in src
    assert _WRITE_OLD.search(src) is None


def test_snapshot_writers_use_analytics_qualified_names() -> None:
    src = (_ROOT / "services/operational_overview_snapshot.py").read_text(encoding="utf-8")
    assert "INSERT INTO analytics.overview_snapshot_run" in src
    assert "INSERT INTO analytics.overview_snapshot_section" in src
    assert "INSERT INTO analytics.overview_snapshot_order" in src
    assert "INSERT INTO analytics.overview_snapshot_status" in src
    assert "FROM analytics.overview_order_line" in src
    assert _WRITE_OLD.search(src) is None
