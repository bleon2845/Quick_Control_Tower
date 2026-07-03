"""Tests for mintsoft_orders_analytics refresh window and mode resolution."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from services.etl.mintsoft_orders_analytics_transform import (
    _INSERT_NEW_SQL,
    _SELECT_DESPATCHED_RECENT_BATCH_SQL,
    _dataframe_to_analytics_records,
    _resolve_refresh_mode,
    despatch_window_start_utc,
)


def test_insert_sql_is_insert_only_on_conflict() -> None:
    sql = str(_INSERT_NEW_SQL)
    assert "ON CONFLICT" in sql
    assert "DO NOTHING" in sql
    assert "DO UPDATE" not in sql


def test_despatched_batch_sql_excludes_existing_analytics_rows() -> None:
    sql = str(_SELECT_DESPATCHED_RECENT_BATCH_SQL)
    assert "mintsoft_orders_analytics" in sql
    assert "NOT EXISTS" in sql
    assert "client_short_name" in sql or "CLIENTSHORTNAME" in sql


def test_analytics_record_keeps_client_shortname_from_row() -> None:
    run_at = datetime(2026, 7, 2, 0, 0, 0, tzinfo=timezone.utc)
    df = pd.DataFrame(
        [
            {
                "_PK_CLIENT_ID": 42,
                "_PK_ORDER_ID": 1,
                "_PK_ORDER_ITEM_ID": 0,
                "CLIENTSHORTNAME": "From API",
                "ORDERNUMBER": "ORD-1",
            }
        ]
    )
    records = _dataframe_to_analytics_records(df, refreshed_at=run_at)
    assert len(records) == 1
    assert records[0]["client_shortname"] == "From API"


def test_despatch_window_start_utc_five_days_before_today_midnight() -> None:
    run_at = datetime(2026, 7, 2, 15, 30, 0, tzinfo=timezone.utc)
    start = despatch_window_start_utc(run_at=run_at, days_back=5)
    assert start == datetime(2026, 6, 27, 0, 0, 0, tzinfo=timezone.utc)


def test_resolve_refresh_mode_default_is_despatched_recent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ETL_ORDERS_ANALYTICS_REFRESH_MODE", raising=False)
    monkeypatch.delenv("ETL_ORDERS_ANALYTICS_REFRESH_ALL", raising=False)
    assert _resolve_refresh_mode() == "despatched_recent"


def test_resolve_refresh_mode_legacy_refresh_all_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ETL_ORDERS_ANALYTICS_REFRESH_ALL", "true")
    assert _resolve_refresh_mode() == "all"


def test_resolve_refresh_mode_explicit_despatched_recent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ETL_ORDERS_ANALYTICS_REFRESH_MODE", "despatched_recent")
    assert _resolve_refresh_mode() == "despatched_recent"
