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


def test_finance_snapshot_stream_falls_back_to_previous_version(monkeypatch) -> None:
    from api.app.services.finance.snapshot_service import read_finance_snapshot_stream

    params = FinanceFilterParams(
        year=2026, month=11, business_line="All", bdm="All", customer="All"
    )
    calls: list[str] = []

    def _fake_sections(*, snapshot_key: str, **kwargs):
        del kwargs
        calls.append(snapshot_key)
        if snapshot_key.startswith("budget-compliance-1:"):
            return {
                "summary": {"ytdBlCards": [{"bl": "DRAYAGE"}]},
                "charts": None,
                "tables_meta": None,
            }
        return {"summary": None, "charts": None, "tables_meta": None}

    monkeypatch.setattr(
        "api.app.services.finance.snapshot_service.read_snapshot_stream_sections",
        _fake_sections,
    )
    monkeypatch.setattr(
        "api.app.services.finance.snapshot_service.module_source_token",
        lambda module: "token",
    )
    payload = read_finance_snapshot_stream(params)
    assert payload["summary"]["ytdBlCards"][0]["bl"] == "DRAYAGE"
    assert calls[0].startswith("budget-compliance-2:")
    assert calls[1].startswith("budget-compliance-1:")


def test_finance_snapshot_stream_falls_back_to_unversioned_key(monkeypatch) -> None:
    from api.app.services.finance.snapshot_service import read_finance_snapshot_stream
    from api.app.services.snapshot.keys import finance_snapshot_key

    params = FinanceFilterParams(
        year=2026, month=11, business_line="All", bdm="All", customer="All"
    )
    unversioned = finance_snapshot_key(params)
    calls: list[str] = []

    def _fake_sections(*, snapshot_key: str, **kwargs):
        del kwargs
        calls.append(snapshot_key)
        if snapshot_key == unversioned:
            return {
                "summary": {"ytdBlCards": [{"bl": "TRANSFER"}]},
                "charts": {"ok": True},
                "tables_meta": None,
            }
        return {"summary": None, "charts": None, "tables_meta": None}

    monkeypatch.setattr(
        "api.app.services.finance.snapshot_service.read_snapshot_stream_sections",
        _fake_sections,
    )
    monkeypatch.setattr(
        "api.app.services.finance.snapshot_service.module_source_token",
        lambda module: "token",
    )
    payload = read_finance_snapshot_stream(params)
    assert payload["summary"]["ytdBlCards"][0]["bl"] == "TRANSFER"
    assert calls[0].startswith("budget-compliance-2:")
    assert calls[1].startswith("budget-compliance-1:")
    assert calls[2] == unversioned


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


def test_finance_dashboard_snapshots_job_builds_default_periods(
    monkeypatch,
) -> None:
    from services.etl.sync_finance_dashboard_snapshots import run_sync

    built: list[tuple[int, int]] = []
    warmed: dict[str, object] = {}

    monkeypatch.setattr(
        "services.etl.sync_finance_dashboard_snapshots.begin_etl_sync",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "services.etl.sync_finance_dashboard_snapshots.finish_etl_sync",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "services.etl.sync_finance_dashboard_snapshots._refresh_inactive_for_periods",
        lambda periods: 4,
    )

    def _fake_build(year: int, month: int):
        built.append((year, month))
        return {"year": year, "month": month}

    monkeypatch.setattr(
        "api.app.services.finance.snapshot_service.build_finance_snapshots_for_period",
        _fake_build,
    )
    monkeypatch.setattr(
        "api.app.services.finance.warm_cache.default_finance_warm_periods",
        lambda: [(2026, 10), (2026, 9)],
    )

    def _fake_warm(*, periods=None):
        warmed["periods"] = list(periods or [])

    monkeypatch.setattr(
        "api.app.services.finance.warm_cache.warm_finance_caches",
        _fake_warm,
    )

    count = run_sync(triggered_by="test")
    assert count == 2
    assert built == [(2026, 10), (2026, 9)]
    assert warmed["periods"] == [(2026, 10), (2026, 9)]


def test_kpi_filter_json_includes_tab() -> None:
    params = KpiFilterParams(client="ACME")
    payload = kpi_filter_json(params, tab="return")
    assert payload["client"] == "ACME"
    assert payload["tab"] == "return"
