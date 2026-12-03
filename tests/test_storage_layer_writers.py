"""Escritores Storage no deben DELETE/INSERT/TRUNCATE sobre nombres viejos (vistas)."""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]

_WRITE_OLD = re.compile(
    r"(?is)\b(?:TRUNCATE\s+TABLE|DELETE\s+FROM|INSERT\s+INTO|UPDATE)\s+"
    r"(?:public\.)?(?:warehouse_location|warehouse_storage_location)\b"
)


def test_location_store_writes_raw_and_warehouse_location() -> None:
    src = (_ROOT / "services/warehouse_location_store.py").read_text(encoding="utf-8")
    assert "INSERT INTO raw.mintsoft_location" in src
    assert "INSERT INTO warehouse.location" in src
    assert "DELETE FROM warehouse.location" in src
    assert "execute_values" in src
    assert _WRITE_OLD.search(src) is None


def test_finance_storage_writes_analytics_snapshot() -> None:
    src = (_ROOT / "services/finance_warehouse_storage.py").read_text(encoding="utf-8")
    assert "DELETE FROM analytics.storage_location_snapshot" in src
    assert "INSERT INTO analytics.storage_location_snapshot" in src
    assert "FROM analytics.storage_location_snapshot" in src
    assert _WRITE_OLD.search(src) is None


def test_occupancy_reads_layer_names() -> None:
    src = (_ROOT / "services/warehouse_storage_occupancy.py").read_text(encoding="utf-8")
    assert "FROM warehouse.location" in src
    assert "FROM analytics.storage_location_snapshot" in src
    assert "FROM warehouse_location" not in src
    assert "FROM warehouse_storage_location" not in src
