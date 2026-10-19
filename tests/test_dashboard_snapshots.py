"""Tests for dashboard snapshot keys and store helpers."""

from __future__ import annotations

from datetime import date

from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.snapshot_service import filter_recent_periods
from services.etl.sync_finance_dashboard_snapshots import _successful_period_count
from api.app.services.kpi.common import KpiFilterParams
from api.app.services.snapshot.keys import (
    finance_filter_json,
    finance_snapshot_key,
    kpi_filter_json,
    kpi_snapshot_key_for_dataset,
)


def test_finance_snapshot_key_stable() -> None:
    params = FinanceFilterParams(year=2026, month=6, business_line="All", bdm="All", customer="All")
    key_a = finance_snapshot_key(params)
    key_b = finance_snapshot_key(params)
    assert key_a == key_b
    assert len(key_a) == 16


def test_finance_snapshot_key_changes_with_filters() -> None:
    base = FinanceFilterParams(year=2026, month=6)
    other = FinanceFilterParams(year=2026, month=7)
    assert finance_snapshot_key(base) != finance_snapshot_key(other)


def test_finance_filter_json_shape() -> None:
    params = FinanceFilterParams(year=2026, month=6, business_line="LTL")
    payload = finance_filter_json(params)
    assert payload["year"] == 2026
    assert payload["businessLine"] == "LTL"


def test_kpi_snapshot_key_includes_tab() -> None:
    params = KpiFilterParams()
    total = kpi_snapshot_key_for_dataset("inbound", params, tab="total")
    normal = kpi_snapshot_key_for_dataset("inbound", params, tab="normal")
    assert total != normal


def test_filter_recent_periods_keeps_current_and_lookback() -> None:
    periods = [(2025, 1), (2025, 12), (2026, 1), (2026, 9), (2026, 10)]
    kept = filter_recent_periods(periods, months_back=2, today=date(2026, 10, 18))
    assert kept == [(2026, 9), (2026, 10)]


def test_successful_period_count_ignores_errors() -> None:
    snapshots = [
        {"year": 2026, "month": 9},
        {"year": 2026, "month": 10, "error": "boom"},
        "bad",
    ]
    assert _successful_period_count(snapshots) == 1


def test_kpi_filter_json_includes_tab() -> None:
    params = KpiFilterParams(client="ACME")
    payload = kpi_filter_json(params, tab="return")
    assert payload["client"] == "ACME"
    assert payload["tab"] == "return"
