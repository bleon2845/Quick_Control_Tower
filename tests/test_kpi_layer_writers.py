"""Escritores KPI no deben INSERT/UPDATE/DELETE/TRUNCATE sobre nombres viejos (vistas)."""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]

_OLD_NAMES = (
    "inbound_monthly_kpi_archive",
    "inbound_monthly_kpi_recent",
    "inbound_monthly_ontime_archive",
    "inbound_monthly_ontime_recent",
    "outbound_monthly_kpi_archive",
    "outbound_monthly_kpi_recent",
    "outbound_monthly_ontime_archive",
    "outbound_monthly_ontime_recent",
    "outbound_monthly_ontime_overrides",
    "kpi_in_full_novedad",
    "kpi_in_full_order",
    "kpi_on_time_novedad",
)

_WRITE_OLD = re.compile(
    r"(?is)\b(?:TRUNCATE\s+TABLE|DELETE\s+FROM|INSERT\s+INTO|UPDATE)\s+"
    r"(?:public\.)?(?:" + "|".join(_OLD_NAMES) + r")\b"
)


def test_monthly_layer_writers_use_analytics_and_warehouse() -> None:
    inbound = (_ROOT / "services/inbound_monthly_kpi_layers.py").read_text(encoding="utf-8")
    outbound = (_ROOT / "services/outbound_monthly_kpi_layers.py").read_text(encoding="utf-8")
    assert 'TABLE_KPI_ARCHIVE = "analytics.inbound_monthly_kpi_archive"' in inbound
    assert 'TABLE_KPI_ARCHIVE = "analytics.outbound_monthly_kpi_archive"' in outbound
    assert 'TABLE_ONTIME_OVERRIDES = "warehouse.outbound_ontime_override"' in outbound
    assert _WRITE_OLD.search(inbound) is None
    assert _WRITE_OLD.search(outbound) is None


def test_in_full_and_on_time_writers_use_warehouse() -> None:
    in_full = (_ROOT / "services/kpi_in_full.py").read_text(encoding="utf-8")
    on_time = (_ROOT / "services/kpi_on_time.py").read_text(encoding="utf-8")
    assert "INSERT INTO warehouse.in_full_issue" in in_full
    assert "UPDATE warehouse.in_full_issue" in in_full
    assert "DELETE FROM warehouse.in_full_issue" in in_full
    assert "INSERT INTO warehouse.on_time_issue" in on_time
    assert "UPDATE warehouse.on_time_issue" in on_time
    assert "DELETE FROM warehouse.on_time_issue" in on_time
    assert _WRITE_OLD.search(in_full) is None
    assert _WRITE_OLD.search(on_time) is None
