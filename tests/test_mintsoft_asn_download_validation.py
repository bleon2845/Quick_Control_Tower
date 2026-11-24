"""Tests for Mintsoft ASN download validation ETL (flat table + api_client_seq)."""

from __future__ import annotations

from uuid import uuid4

import pytest

from services.etl.sync_mintsoft_asn_download_validation import (
    PartialAsnValidationInsertError,
    build_validation_params,
    detail_row_to_validation_params,
    insert_validation_rows,
    summarize_rows_by_client_seq,
)


def test_build_asn_detail_records_preserves_api_client_seq() -> None:
    from services.api.asn_list import build_asn_detail_records

    asns = [
        {
            "ID": 100,
            "POReference": "PO-1",
            "_requested_client_id": 42,
            "_api_client_seq": 2,
            "Items": [{"ID": 501, "SKU": "SKU-A", "QuantityExpected": 10}],
        }
    ]
    rows = build_asn_detail_records(asns)
    assert len(rows) == 1
    assert rows[0]["_API_CLIENT_SEQ"] == 2
    assert rows[0]["ID"] == 100
    assert rows[0]["ITEM_SKU"] == "SKU-A"


def test_detail_row_to_validation_params_maps_columns() -> None:
    run_id = uuid4()
    record = detail_row_to_validation_params(
        {
            "_API_CLIENT_SEQ": 3,
            "REQUESTED_CLIENT_ID": 42,
            "ID": 200,
            "ITEM_ID": 501,
            "POREFERENCE": "PO-2",
            "ASNSTATUS_NAME": "Booked In",
            "ITEM_SKU": "SKU-Z",
            "BOOKEDINDATE": "2026-03-01T10:00:00Z",
        },
        validation_run_id=run_id,
    )
    assert record is not None
    assert record["api_client_seq"] == 3
    assert record["client_id"] == 42
    assert record["asn_id"] == 200
    assert record["asn_item_id"] == 501
    assert record["po_reference"] == "PO-2"
    assert record["asn_status_name"] == "Booked In"
    assert record["item_sku"] == "SKU-Z"
    assert record["validation_run_id"] == run_id
    assert record["booked_in_date"] is not None


def test_summarize_rows_by_client_seq() -> None:
    run_id = uuid4()
    params = build_validation_params(
        [
            {
                "_API_CLIENT_SEQ": 1,
                "REQUESTED_CLIENT_ID": 7,
                "ID": 1,
                "ITEM_ID": 0,
                "ASNSTATUS_NAME": "BOOKEDIN",
            },
            {
                "_API_CLIENT_SEQ": 1,
                "REQUESTED_CLIENT_ID": 7,
                "ID": 2,
                "ITEM_ID": 0,
                "ASNSTATUS_NAME": "BOOKEDIN",
            },
            {
                "_API_CLIENT_SEQ": 2,
                "REQUESTED_CLIENT_ID": 42,
                "ID": 3,
                "ITEM_ID": 0,
                "ASNSTATUS_NAME": "BOOKEDIN-PARTIAL",
            },
        ],
        validation_run_id=run_id,
    )
    assert summarize_rows_by_client_seq(params) == {1: 2, 2: 1}


def test_partial_asn_validation_insert_error_carries_committed_count() -> None:
    err = PartialAsnValidationInsertError("failed mid-run", rows_committed=1200)
    assert err.rows_committed == 1200
    assert "failed" in str(err)


def test_resolve_etl_asn_api_params_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from services.api.asn_list import describe_etl_asn_api_params, resolve_etl_asn_api_params

    monkeypatch.delenv("ETL_ASN_SINCE_DATE", raising=False)
    monkeypatch.delenv("ETL_ASN_TO_DATE", raising=False)
    monkeypatch.delenv("ETL_ASN_STATUS_ID", raising=False)
    monkeypatch.delenv("ETL_ASN_DATE_RANGE", raising=False)
    api_params, mode = resolve_etl_asn_api_params()
    assert mode == "booked_in_interval"
    assert "BookedInStartInterval" in api_params
    assert "BookedInEndInterval" in api_params
    msg = describe_etl_asn_api_params(api_params, mode=mode)
    assert "BookedInStartInterval=" in msg


def test_resolve_etl_asn_api_params_custom(monkeypatch: pytest.MonkeyPatch) -> None:
    from services.api.asn_list import resolve_etl_asn_api_params

    monkeypatch.setenv("ETL_ASN_DATE_RANGE", "custom")
    monkeypatch.setenv("ETL_ASN_SINCE_DATE", "2026-01-01T00:00:00")
    monkeypatch.setenv("ETL_ASN_STATUS_ID", "5")
    api_params, mode = resolve_etl_asn_api_params()
    assert mode == "custom"
    assert api_params["SinceDate"] == "2026-01-01T00:00:00"
    assert api_params["ASNStatusId"] == 5


def test_asn_booked_in_interval_params_midnight_start() -> None:
    from datetime import datetime, timezone

    from services.api.asn_list import asn_booked_in_interval_params

    end = datetime(2026, 6, 10, 15, 30, 0, tzinfo=timezone.utc)
    params = asn_booked_in_interval_params(days_back=5, end_dt=end)
    assert params["BookedInEndInterval"] == "2026-06-10T15:30:00"
    assert params["BookedInStartInterval"] == "2026-06-05T00:00:00"


def test_detail_row_to_validation_params_enriches_short_name_from_catalog() -> None:
    run_id = uuid4()
    record = detail_row_to_validation_params(
        {
            "_API_CLIENT_SEQ": 1,
            "REQUESTED_CLIENT_ID": 42,
            "ID": 200,
            "ITEM_ID": 0,
            "POREFERENCE": "PO-2",
            "ASNSTATUS_NAME": "BOOKEDIN",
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
        "services.etl.sync_mintsoft_asn_download_validation.engine",
        FakeEngine(),
    )
    assert insert_validation_rows([]) == 0
    assert any("TRUNCATE" in c for c in calls)
