"""Customer KPI IN FULL Excel parse and unique ORDER+SKU key."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pandas as pd

from services.kpi_in_full import (
    EXCEL_COLUMNS,
    delete_in_full_records,
    classify_issue_family,
    is_approved_status,
    normalize_customer_filter,
    normalize_in_full_order_number,
    parse_in_full_dataframe,
    parse_in_full_excel,
    parse_kpi_year_month,
    record_from_manual,
    sanitize_in_full_patch,
    template_excel_bytes,
)


def test_parse_maps_excel_columns_and_normalizes_keys() -> None:
    df = pd.DataFrame(
        [
            {
                "CUSTOMER": "Benecasa",
                "REPORT DATE": "2026-09-01",
                "ORDER DATE": "2026-08-28",
                "RESOLUTION DATE": "",
                "ORDER": 1001.0,
                "TYPE": "Short",
                "RESPONSIBLE": "Ops",
                "SKU": 55.0,
                "QTY": 2,
                "COST": "12.50",
                "STATUS": "Open",
                "COMMENTS": "Missing units",
            }
        ]
    )
    records, errors = parse_in_full_dataframe(df)
    assert errors == []
    assert len(records) == 1
    row = records[0]
    assert row["order_number"] == "1001"
    assert row["sku"] == "55"
    assert row["customer"] == "Benecasa"
    assert row["report_date"] == date(2026, 9, 1)
    assert row["order_date"] == date(2026, 8, 28)
    assert row["issue_type"] == "Short"
    assert row["qty"] == 2.0
    assert row["cost"] == 12.5
    assert row["status"] == "Open"


def test_parse_skips_rows_without_order_or_sku() -> None:
    df = pd.DataFrame(
        [
            {"ORDER": "", "SKU": "A1", "CUSTOMER": "X"},
            {"ORDER": "O-1", "SKU": "", "CUSTOMER": "X"},
            {"ORDER": "O-1", "SKU": "A1", "CUSTOMER": "X"},
        ]
    )
    records, errors = parse_in_full_dataframe(df)
    assert len(records) == 1
    assert records[0]["order_number"] == "O-1"
    assert records[0]["sku"] == "A1"
    assert len(errors) == 2


def test_parse_last_duplicate_order_sku_wins() -> None:
    df = pd.DataFrame(
        [
            {"ORDER": "O-9", "SKU": "S1", "STATUS": "Open", "COMMENTS": "first"},
            {"ORDER": "O-9", "SKU": "S1", "STATUS": "Closed", "COMMENTS": "second"},
        ]
    )
    records, errors = parse_in_full_dataframe(df)
    assert errors == []
    assert len(records) == 1
    assert records[0]["status"] == "Closed"
    assert records[0]["comments"] == "second"


def test_parse_without_order_date_column() -> None:
    df = pd.DataFrame([{"ORDER": "O-1", "SKU": "A1", "CUSTOMER": "LANDERS", "TYPE": "Excess"}])
    records, errors = parse_in_full_dataframe(df)
    assert errors == []
    assert records[0]["order_date"] is None
    assert records[0]["issue_type"] == "Excess"


def test_parse_rejects_missing_order_column() -> None:
    df = pd.DataFrame([{"SKU": "A1", "CUSTOMER": "X"}])
    try:
        parse_in_full_dataframe(df)
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "ORDER" in str(exc)


def test_manual_payload_requires_order_and_sku() -> None:
    try:
        record_from_manual({"customer": "X", "sku": "A"})
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "ORDER" in str(exc)


def test_template_has_expected_columns() -> None:
    content, filename = template_excel_bytes()
    assert filename.endswith(".xlsx")
    df = pd.read_excel(BytesIO(content), engine="openpyxl")
    assert list(df.columns) == list(EXCEL_COLUMNS)


def test_parse_excel_bytes_roundtrip() -> None:
    df = pd.DataFrame(
        [
            {
                "CUSTOMER": "Acme",
                "REPORT DATE": date(2026, 1, 15),
                "ORDER DATE": date(2026, 1, 10),
                "RESOLUTION DATE": date(2026, 1, 20),
                "ORDER": "ORD-22",
                "TYPE": "Damage",
                "RESPONSIBLE": "QA",
                "SKU": "SKU-9",
                "QTY": 1,
                "COST": 4,
                "STATUS": "Open",
                "COMMENTS": "ok",
            }
        ]
    )
    buffer = BytesIO()
    df.to_excel(buffer, index=False, engine="openpyxl")
    records, errors = parse_in_full_excel(buffer.getvalue())
    assert errors == []
    assert records[0]["order_number"] == "ORD-22"
    assert records[0]["sku"] == "SKU-9"
    assert records[0]["resolution_date"] == date(2026, 1, 20)


def test_sanitize_in_full_patch_maps_allowed_fields_only() -> None:
    cleaned = sanitize_in_full_patch(
        {
            "status": "Approved",
            "type": "Missing Part",
            "orderNumber": "should-ignore",
            "sku": "should-ignore",
            "qty": "3",
        }
    )
    assert cleaned["status"] == "Approved"
    assert cleaned["issue_type"] == "Missing Part"
    assert cleaned["qty"] == 3.0
    assert "order_number" not in cleaned
    assert "sku" not in cleaned


def test_delete_empty_keys_returns_zero() -> None:
    assert delete_in_full_records([]) == {"deleted": 0}
    assert delete_in_full_records([("", "SKU-1"), ("ORD-1", "")]) == {"deleted": 0}


def test_normalize_customer_filter_treats_all_as_unrestricted() -> None:
    assert normalize_customer_filter("") == ""
    assert normalize_customer_filter("All") == ""
    assert normalize_customer_filter("  all  ") == ""
    assert normalize_customer_filter("BENECASA") == "BENECASA"
    assert normalize_customer_filter(" Benecasa ") == "Benecasa"


def test_normalize_order_number_strips_mintsoft_suffixes() -> None:
    assert normalize_in_full_order_number("26001743-SO-00011") == "26001743"
    assert normalize_in_full_order_number("26000023-ST-00011") == "26000023"
    assert normalize_in_full_order_number("26001743") == "26001743"


def test_approved_status_accepts_excel_typo() -> None:
    assert is_approved_status("APROVED")
    assert is_approved_status("Approved")
    assert is_approved_status("APPROVED")
    assert not is_approved_status("DENIED")
    assert not is_approved_status("Pending")


def test_parse_kpi_year_month_maps_named_month() -> None:
    assert parse_kpi_year_month("2026", "November") == (2026, 11)
    assert parse_kpi_year_month("All", "All") == (0, 0)
    assert parse_kpi_year_month("", "") == (0, 0)


def test_classify_issue_family_maps_excel_types() -> None:
    assert classify_issue_family("Missing Part") == "shortage"
    assert classify_issue_family("Shortage") == "shortage"
    assert classify_issue_family("Excess") == "overage"
    assert classify_issue_family("Overage") == "overage"


def test_first_existing_key_returns_first_file_match() -> None:
    from services.kpi_in_full import duplicate_in_full_upload_message, first_existing_in_full_key

    incoming = [("O-1", "A"), ("O-2", "B"), ("O-3", "C")]
    existing = {("O-3", "C"), ("O-2", "B")}
    assert first_existing_in_full_key(incoming, existing=existing) == ("O-2", "B")
    assert first_existing_in_full_key([("O-9", "Z")], existing=existing) is None
    message = duplicate_in_full_upload_message("O-2", "B")
    assert "O-2" in message
    assert "B" in message
    assert "not loaded" in message.lower()
