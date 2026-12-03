"""Tests for mintsoft_orders_analytics refresh window and mode resolution."""

from __future__ import annotations

from datetime import datetime, timezone
import json

import pandas as pd
import pytest

from services.constants.outbound_constants import COLUMNS_DELETE_API
from services.etl.mintsoft_orders_analytics_transform import (
    _BACKFILL_NUMBEROFPARCELS_SQL,
    _INSERT_NEW_SQL,
    _SELECT_DESPATCHED_RECENT_BATCH_SQL,
    _dataframe_to_analytics_records,
    _resolve_refresh_mode,
    despatch_window_start_utc,
)
from services.outbound_orders_pipeline import transform_orders_detail_for_analytics


def test_insert_sql_is_insert_only_on_conflict() -> None:
    sql = str(_INSERT_NEW_SQL)
    assert "ON CONFLICT" in sql
    assert "DO NOTHING" in sql
    assert "DO UPDATE" not in sql


def test_columns_delete_api_keeps_numberofparcels() -> None:
    assert "NUMBEROFPARCELS" not in COLUMNS_DELETE_API


def test_backfill_sql_copies_numberofparcels_from_list() -> None:
    sql = str(_BACKFILL_NUMBEROFPARCELS_SQL)
    assert "analytics.order_line" in sql
    assert "staging.mintsoft_order_line" in sql
    assert "NUMBEROFPARCELS" in sql
    assert "row_payload" in sql
    assert "analytics_row" in sql


def test_analytics_record_keeps_numberofparcels() -> None:
    run_at = datetime(2026, 7, 2, 0, 0, 0, tzinfo=timezone.utc)
    df = pd.DataFrame(
        [
            {
                "_PK_CLIENT_ID": 52,
                "_PK_ORDER_ID": 15264,
                "_PK_ORDER_ITEM_ID": 1,
                "CLIENTSHORTNAME": "BENECASA",
                "ORDERNUMBER": "ORD0262312",
                "NUMBEROFPARCELS": 61,
            }
        ]
    )
    records = _dataframe_to_analytics_records(df, refreshed_at=run_at)
    assert len(records) == 1
    payload = json.loads(records[0]["analytics_row"])
    assert payload["NUMBEROFPARCELS"] == 61


def test_transform_keeps_numberofparcels() -> None:
    df = pd.DataFrame(
        [
            {
                "CLIENTSHORTNAME": "BENECASA",
                "ORDERNUMBER": "ORD-1",
                "ORDERSTATUSID": 4,
                "ORDERDATE": "2026-07-01T12:00:00Z",
                "DESPATCHDATE": "2026-07-02T16:00:00Z",
                "REQUIREDDESPATCHDATE": "2026-07-02T16:00:00Z",
                "PICKINGSTARTTIME": "2026-07-01T14:00:00Z",
                "PICKINGFINISHTIME": "2026-07-02T10:00:00Z",
                "CHANNEL_NAME": "API",
                "FIRSTNAME": "Test",
                "COMPANYNAME": "Benecasa",
                "NUMBEROFPARCELS": 4,
            }
        ]
    )
    out = transform_orders_detail_for_analytics(df)
    assert "NUMBEROFPARCELS" in out.columns
    assert int(out.iloc[0]["NUMBEROFPARCELS"]) == 4


def test_despatched_batch_sql_excludes_existing_analytics_rows() -> None:
    sql = str(_SELECT_DESPATCHED_RECENT_BATCH_SQL)
    assert "analytics.order_line" in sql or "NOT EXISTS" in sql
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
