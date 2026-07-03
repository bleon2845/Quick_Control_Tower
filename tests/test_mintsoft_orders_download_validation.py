"""Tests for Mintsoft orders download validation ETL (flat table + api_page)."""

from __future__ import annotations

import pytest
from uuid import uuid4

from services.etl.sync_mintsoft_orders_download_validation import (
    PartialValidationInsertError,
    build_validation_params,
    detail_row_to_validation_params,
    insert_validation_rows,
    summarize_rows_by_page,
)


def test_build_orders_detail_records_preserves_api_page() -> None:
    from services.api.orders_list import build_orders_detail_records

    orders = [
        {
            "ID": 100,
            "OrderNumber": "ORD-1",
            "_requested_client_id": 42,
            "_api_page": 2,
            "OrderItems": [{"ID": 501, "SKU": "SKU-A", "Quantity": 1}],
        }
    ]
    rows = build_orders_detail_records(orders)
    assert len(rows) == 1
    assert rows[0]["_API_PAGE"] == 2
    assert rows[0]["ID"] == 100
    assert rows[0]["ITEM_SKU"] == "SKU-A"


def test_detail_row_to_validation_params_maps_columns() -> None:
    run_id = uuid4()
    record = detail_row_to_validation_params(
        {
            "_API_PAGE": 3,
            "REQUESTED_CLIENT_ID": 42,
            "ID": 200,
            "ITEM_ID": 0,
            "ORDERNUMBER": "ORD-2",
            "ORDER_STATUS_NAME": "NEW",
            "ITEM_SKU": "SKU-Z",
        },
        validation_run_id=run_id,
    )
    assert record is not None
    assert record["api_page"] == 3
    assert record["client_id"] == 42
    assert record["order_id"] == 200
    assert record["order_number"] == "ORD-2"
    assert record["order_status_name"] == "NEW"
    assert record["item_sku"] == "SKU-Z"
    assert record["validation_run_id"] == run_id


def test_summarize_rows_by_page() -> None:
    run_id = uuid4()
    params = build_validation_params(
        [
            {"_API_PAGE": 1, "REQUESTED_CLIENT_ID": 1, "ID": 1, "ITEM_ID": 0},
            {"_API_PAGE": 1, "REQUESTED_CLIENT_ID": 1, "ID": 2, "ITEM_ID": 0},
            {"_API_PAGE": 2, "REQUESTED_CLIENT_ID": 1, "ID": 3, "ITEM_ID": 0},
        ],
        validation_run_id=run_id,
    )
    assert summarize_rows_by_page(params) == {1: 2, 2: 1}


def test_partial_validation_insert_error_carries_committed_count() -> None:
    err = PartialValidationInsertError("failed mid-run", rows_committed=5000)
    assert err.rows_committed == 5000
    assert "failed" in str(err)


def test_resolve_etl_orders_date_range_yesterday_today(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.api.orders_list import (
        describe_etl_orders_date_range,
        resolve_etl_orders_date_range,
    )

    monkeypatch.setenv("ETL_ORDERS_DATE_RANGE", "yesterday_today")
    api_params, use_filter, months, mode = resolve_etl_orders_date_range()
    assert mode == "yesterday_today"
    assert use_filter is False
    assert api_params is not None
    assert "SinceDespatchDate" in api_params
    assert "ToDespatchDate" in api_params
    msg = describe_etl_orders_date_range(
        api_params, use_date_filter=use_filter, months_back=months, mode=mode
    )
    assert "SinceDespatchDate=" in msg


def test_detail_row_to_validation_params_enriches_short_name_from_catalog() -> None:
    run_id = uuid4()
    record = detail_row_to_validation_params(
        {
            "_API_PAGE": 1,
            "REQUESTED_CLIENT_ID": 42,
            "ID": 200,
            "ITEM_ID": 0,
            "ORDERNUMBER": "ORD-2",
        },
        validation_run_id=run_id,
        client_shortname_lookup={42: "FOCO"},
    )
    assert record is not None
    assert record["client_short_name"] == "FOCO"


def test_insert_validation_rows_empty_truncates_only(monkeypatch) -> None:
    calls: list[str] = []

    class FakeConn:
        def execute(self, sql, *_args, **_kwargs):
            calls.append(str(sql))

    class FakeBegin:
        def __enter__(self):
            return FakeConn()

        def __exit__(self, *_args):
            return False

    class FakeEngine:
        def begin(self):
            return FakeBegin()

    monkeypatch.setattr(
        "services.etl.sync_mintsoft_orders_download_validation.engine",
        FakeEngine(),
    )
    assert insert_validation_rows([]) == 0
    assert any("TRUNCATE" in c for c in calls)
