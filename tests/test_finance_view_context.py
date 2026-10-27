"""Tests for finance view context helpers."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pytest

from services.finance_view_context import (
    FINANCE_REFRESH_TOKEN_ETL_PIPELINES,
    calendar_default_analysis_period,
    get_finance_refresh_token,
    load_last_analysis_period,
    resolve_default_analysis_period,
)


class _FakeConnection:
    def __init__(self, *, scalar_results: list[Any] | None = None, rows: list[dict] | None = None):
        self._scalar_results = list(scalar_results or [])
        self._rows = list(rows or [])

    def execute(self, _sql, _params=None):
        return self

    def scalar(self):
        if self._scalar_results:
            return self._scalar_results.pop(0)
        return None

    def mappings(self):
        return self

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return self._rows

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class _FakeEngine:
    def __init__(self, conn: _FakeConnection):
        self._conn = conn

    def connect(self):
        return self._conn


def test_load_last_analysis_period_returns_latest_quickapp_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = _FakeConnection(rows=[{"year_val": 2026, "month_val": 5}])
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    assert load_last_analysis_period() == (2026, 5)


def test_load_last_analysis_period_returns_none_when_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = _FakeConnection(rows=[])
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    assert load_last_analysis_period() is None


def test_calendar_default_analysis_period_previous_month_through_day_10() -> None:
    assert calendar_default_analysis_period(date(2026, 10, 1)) == (2026, 9)
    assert calendar_default_analysis_period(date(2026, 10, 10)) == (2026, 9)
    assert calendar_default_analysis_period(date(2026, 1, 10)) == (2025, 12)


def test_calendar_default_analysis_period_current_month_from_day_11() -> None:
    assert calendar_default_analysis_period(date(2026, 10, 11)) == (2026, 10)
    assert calendar_default_analysis_period(date(2026, 10, 15)) == (2026, 10)


def test_resolve_default_analysis_period_uses_previous_month_through_day_10() -> None:
    month_options = [
        (2026, 10, "October 2026"),
        (2026, 9, "September 2026"),
    ]

    label = resolve_default_analysis_period(
        month_options,
        selected_label=None,
        today=date(2026, 10, 10),
    )

    assert label == "September 2026"


def test_resolve_default_analysis_period_uses_current_month_from_day_11() -> None:
    month_options = [
        (2026, 10, "October 2026"),
        (2026, 9, "September 2026"),
    ]

    label = resolve_default_analysis_period(
        month_options,
        selected_label=None,
        today=date(2026, 10, 15),
    )

    assert label == "October 2026"


def test_resolve_default_analysis_period_ignores_last_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    month_options = [
        (2026, 10, "October 2026"),
        (2026, 9, "September 2026"),
    ]
    conn = _FakeConnection(rows=[{"year_val": 2026, "month_val": 9}])
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    label = resolve_default_analysis_period(
        month_options,
        selected_label=None,
        today=date(2026, 10, 15),
    )

    assert label == "October 2026"


def test_resolve_default_analysis_period_keeps_valid_session_selection() -> None:
    month_options = [
        (2026, 6, "June 2026"),
        (2026, 5, "May 2026"),
    ]

    label = resolve_default_analysis_period(
        month_options,
        selected_label="June 2026",
        today=date(2026, 10, 15),
    )

    assert label == "June 2026"


def test_get_finance_refresh_token_changes_when_synced_at_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stamp_a = datetime(2026, 6, 10, 14, 32, tzinfo=timezone.utc)
    stamp_b = datetime(2026, 6, 11, 8, 0, tzinfo=timezone.utc)

    def _load_meta(*, eng=None):
        del eng
        return {
            "quickbooks": {"row_count": 100, "synced_at": stamp_a},
            "primus": {"row_count": 50, "synced_at": stamp_a},
        }

    conn = _FakeConnection(scalar_results=["2026-06-10T14:32:00+00:00", ""])
    monkeypatch.setattr("services.finance_view_context.load_finance_snapshot_meta", _load_meta)
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    token_a = get_finance_refresh_token()

    def _load_meta_b(*, eng=None):
        del eng
        return {
            "quickbooks": {"row_count": 120, "synced_at": stamp_b},
            "primus": {"row_count": 50, "synced_at": stamp_a},
        }

    monkeypatch.setattr("services.finance_view_context.load_finance_snapshot_meta", _load_meta_b)
    token_b = get_finance_refresh_token()

    assert token_a != token_b
    assert "sync:" in token_a


def test_finance_refresh_token_etl_pipelines_exclude_bigin() -> None:
    assert "bigin_deals" not in FINANCE_REFRESH_TOKEN_ETL_PIPELINES
    assert "quickbooks_qbo" in FINANCE_REFRESH_TOKEN_ETL_PIPELINES
    assert "primus_finance_daily" in FINANCE_REFRESH_TOKEN_ETL_PIPELINES


def test_build_finance_data_status_manual_quickbooks_and_automatic_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.finance_view_context import build_finance_data_status

    qb_at = datetime(2026, 8, 26, 13, 23, tzinfo=timezone.utc)
    primus_at = datetime(2026, 8, 26, 13, 23, tzinfo=timezone.utc)
    quickapp_at = datetime(2026, 8, 26, 1, 4, tzinfo=timezone.utc)

    def _latest(pipelines, *, eng=None):
        del eng
        names = set(pipelines)
        if "finance_analysis_quickbooks" in names:
            return {
                "pipeline": "finance_analysis_quickbooks",
                "started_at": qb_at,
                "finished_at": qb_at,
                "status": "success",
                "triggered_by": "api_analysis",
            }
        if "primus_finance_daily" in names:
            return {
                "pipeline": "primus_finance_daily",
                "started_at": primus_at,
                "finished_at": primus_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        if "bi_smart_services_report_all" in names:
            return {
                "pipeline": "bi_smart_services_report_all",
                "started_at": quickapp_at,
                "finished_at": quickapp_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        return None

    monkeypatch.setattr("services.finance_view_context._latest_etl_run", _latest)
    monkeypatch.setattr(
        "services.finance_view_context.load_finance_snapshot_meta",
        lambda *, eng=None: {},
    )

    status = build_finance_data_status()

    assert status == (
        "QuickBooks: Manual Update (2026-08-26 08:23) (success) · "
        "Primus: Automatically Update (2026-08-26 08:23) (success) · "
        "QuickApp: Automatically Update (2026-08-25 20:04) (success)"
    )


def test_build_finance_data_status_maps_error_to_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.finance_view_context import build_finance_data_status

    failed_at = datetime(2026, 8, 26, 9, 0, tzinfo=timezone.utc)

    def _latest(pipelines, *, eng=None):
        del eng
        names = set(pipelines)
        if "bi_smart_services_report_all" in names:
            return {
                "pipeline": "bi_smart_services_report_all",
                "started_at": failed_at,
                "finished_at": failed_at,
                "status": "error",
                "triggered_by": "scheduler",
            }
        return None

    monkeypatch.setattr("services.finance_view_context._latest_etl_run", _latest)
    monkeypatch.setattr(
        "services.finance_view_context.load_finance_snapshot_meta",
        lambda *, eng=None: {},
    )

    status = build_finance_data_status()

    assert status == "QuickApp: Automatically Update (2026-08-26 04:00) (failed)"


def test_build_finance_data_status_primus_file_upload_is_manual(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.finance_view_context import build_finance_data_status

    stamp = datetime(2026, 8, 26, 13, 23, tzinfo=timezone.utc)

    def _latest(pipelines, *, eng=None):
        del eng
        names = set(pipelines)
        if "finance_primus_file" in names:
            return {
                "pipeline": "finance_primus_file",
                "started_at": stamp,
                "finished_at": stamp,
                "status": "success",
                "triggered_by": "api_analysis",
            }
        return None

    monkeypatch.setattr("services.finance_view_context._latest_etl_run", _latest)
    monkeypatch.setattr(
        "services.finance_view_context.load_finance_snapshot_meta",
        lambda *, eng=None: {},
    )

    status = build_finance_data_status()

    assert status == "Primus: Manual Update (2026-08-26 08:23) (success)"


def test_build_finance_data_status_ignores_analysis_primus_without_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.finance_view_context import build_finance_data_status

    analysis_at = datetime(2026, 9, 9, 13, 47, tzinfo=timezone.utc)
    scheduler_at = datetime(2026, 9, 9, 1, 3, tzinfo=timezone.utc)

    def _latest(pipelines, *, eng=None):
        del eng
        names = set(pipelines)
        if "finance_analysis_quickbooks" in names:
            return {
                "pipeline": "finance_analysis_quickbooks",
                "started_at": analysis_at,
                "finished_at": analysis_at,
                "status": "success",
                "triggered_by": "api_analysis",
            }
        if "primus_finance_daily" in names:
            return {
                "pipeline": "primus_finance_daily",
                "started_at": scheduler_at,
                "finished_at": scheduler_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        return None

    monkeypatch.setattr("services.finance_view_context._latest_etl_run", _latest)
    monkeypatch.setattr(
        "services.finance_view_context.load_finance_snapshot_meta",
        lambda *, eng=None: {
            "primus": {"row_count": 10, "synced_at": analysis_at},
        },
    )

    status = build_finance_data_status()

    assert status == (
        "QuickBooks: Manual Update (2026-09-09 08:47) (success) · "
        "Primus: Automatically Update (2026-09-08 20:03) (success)"
    )


def test_build_finance_data_status_qbo_etl_is_automatic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.finance_view_context import build_finance_data_status

    qbo_at = datetime(2026, 9, 28, 6, 0, tzinfo=timezone.utc)

    def _latest(pipelines, *, eng=None):
        del eng
        names = set(pipelines)
        if "quickbooks_qbo" in names:
            return {
                "pipeline": "quickbooks_qbo",
                "started_at": qbo_at,
                "finished_at": qbo_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        return None

    monkeypatch.setattr("services.finance_view_context._latest_etl_run", _latest)
    monkeypatch.setattr(
        "services.finance_view_context.load_finance_snapshot_meta",
        lambda *, eng=None: {},
    )

    status = build_finance_data_status()
    assert status == "QuickBooks: Automatically Update (2026-09-28 01:00) (success)"


def test_build_warehouse_data_status_uses_inbound_outbound_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.finance_view_context import build_warehouse_data_status

    inbound_at = datetime(2026, 10, 7, 12, 30, tzinfo=timezone.utc)
    outbound_at = datetime(2026, 10, 7, 16, 0, tzinfo=timezone.utc)
    storage_at = datetime(2026, 10, 7, 6, 25, tzinfo=timezone.utc)

    def _latest(pipelines, *, eng=None):
        del eng
        names = set(pipelines)
        if "mintsoft_asn" in names:
            return {
                "pipeline": "mintsoft_asn",
                "started_at": inbound_at,
                "finished_at": inbound_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        if "mintsoft_orders" in names:
            return {
                "pipeline": "mintsoft_orders",
                "started_at": outbound_at,
                "finished_at": outbound_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        if "warehouse_storage" in names:
            return {
                "pipeline": "warehouse_storage",
                "started_at": storage_at,
                "finished_at": storage_at,
                "status": "success",
                "triggered_by": "scheduler",
            }
        return None

    monkeypatch.setattr("services.finance_view_context._latest_etl_run", _latest)

    status = build_warehouse_data_status()
    assert status == (
        "Inbound: Automatically Update (2026-10-07 07:30) (success) · "
        "Outbound: Automatically Update (2026-10-07 11:00) (success) · "
        "Storage: Automatically Update (2026-10-07 01:25) (success)"
    )
