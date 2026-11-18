"""Customer KPI On Time Excel parse and unique STREAM + ORDER key."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pandas as pd

from services.kpi_on_time import (
    EXCEL_COLUMNS,
    _sql_statements,
    apply_on_time_net,
    attach_justifications,
    delete_on_time_records,
    duplicate_on_time_upload_message,
    justification_report_headers,
    normalize_stream,
    parse_on_time_dataframe,
    parse_on_time_excel,
    record_from_manual,
    row_order_number,
    sanitize_on_time_patch,
    template_excel_bytes,
)


def test_parse_maps_excel_columns_and_normalizes_order() -> None:
    df = pd.DataFrame(
        [
            {
                "CUSTOMER": "Benecasa",
                "REPORT DATE": "2026-09-01",
                "RESOLUTION DATE": "",
                "ORDER": 1001.0,
                "TYPE": "Late Despatch",
                "RESPONSIBLE": "Customer",
                "STATUS": "Pending",
                "COMMENTS": "Late collection",
            }
        ]
    )
    records, errors = parse_on_time_dataframe(df, stream="outbound")
    assert errors == []
    assert len(records) == 1
    row = records[0]
    assert row["stream"] == "outbound"
    assert row["order_number"] == "1001"
    assert row["customer"] == "Benecasa"
    assert row["report_date"] == date(2026, 9, 1)
    assert row["issue_type"] == "Late Despatch"
    assert row["responsible"] == "Customer"
    assert row["status"] == "Pending"


def test_parse_accepts_asn_id_header_for_inbound() -> None:
    df = pd.DataFrame([{"ASN ID": "88421", "CUSTOMER": "LANDERS", "TYPE": "Late Receipt"}])
    records, errors = parse_on_time_dataframe(df, stream="inbound")
    assert errors == []
    assert records[0]["stream"] == "inbound"
    assert records[0]["order_number"] == "88421"
    assert records[0]["issue_type"] == "Late Receipt"


def test_parse_skips_rows_without_order() -> None:
    df = pd.DataFrame(
        [
            {"ORDER": "", "CUSTOMER": "X"},
            {"ORDER": "O-1", "CUSTOMER": "X"},
        ]
    )
    records, errors = parse_on_time_dataframe(df, stream="outbound")
    assert len(records) == 1
    assert records[0]["order_number"] == "O-1"
    assert len(errors) == 1


def test_parse_last_duplicate_order_wins() -> None:
    df = pd.DataFrame(
        [
            {"ORDER": "O-9", "STATUS": "Pending", "COMMENTS": "first"},
            {"ORDER": "O-9", "STATUS": "Approved", "COMMENTS": "second"},
        ]
    )
    records, errors = parse_on_time_dataframe(df, stream="outbound")
    assert errors == []
    assert len(records) == 1
    assert records[0]["status"] == "Approved"
    assert records[0]["comments"] == "second"


def test_parse_rejects_missing_order_column() -> None:
    df = pd.DataFrame([{"CUSTOMER": "X"}])
    try:
        parse_on_time_dataframe(df, stream="outbound")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "ORDER" in str(exc)


def test_manual_payload_requires_order() -> None:
    try:
        record_from_manual({"customer": "X"}, stream="outbound")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "ORDER" in str(exc)


def test_manual_payload_maps_camel_case() -> None:
    record = record_from_manual(
        {
            "customer": "Acme",
            "orderNumber": "ORD-22",
            "reportDate": date(2026, 1, 15),
            "type": "Customer Delay",
            "responsible": "Customer",
            "status": "Approved",
            "comments": "ok",
        },
        stream="inbound",
    )
    assert record["stream"] == "inbound"
    assert record["order_number"] == "ORD-22"
    assert record["issue_type"] == "Customer Delay"
    assert record["responsible"] == "Customer"
    assert record["report_date"] == date(2026, 1, 15)


def test_normalize_stream_rejects_unknown() -> None:
    try:
        normalize_stream("warehouse")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "outbound" in str(exc)


def test_template_has_expected_columns() -> None:
    content, filename = template_excel_bytes(stream="inbound")
    assert filename == "kpi_on_time_inbound_plantilla.xlsx"
    df = pd.read_excel(BytesIO(content), engine="openpyxl")
    assert list(df.columns) == list(EXCEL_COLUMNS)


def test_parse_excel_bytes_roundtrip() -> None:
    df = pd.DataFrame(
        [
            {
                "CUSTOMER": "Acme",
                "REPORT DATE": date(2026, 1, 15),
                "RESOLUTION DATE": date(2026, 1, 20),
                "ORDER": "ORD-22",
                "TYPE": "Carrier Delay",
                "RESPONSIBLE": "Quick",
                "STATUS": "Pending",
                "COMMENTS": "ok",
            }
        ]
    )
    buffer = BytesIO()
    df.to_excel(buffer, index=False, engine="openpyxl")
    records, errors = parse_on_time_excel(buffer.getvalue(), stream="outbound")
    assert errors == []
    assert records[0]["order_number"] == "ORD-22"
    assert records[0]["resolution_date"] == date(2026, 1, 20)


def test_sanitize_on_time_patch_maps_allowed_fields_only() -> None:
    cleaned = sanitize_on_time_patch(
        {
            "status": "Approved",
            "type": "Late Despatch",
            "responsible": "Customer",
            "orderNumber": "should-ignore",
            "stream": "outbound",
        }
    )
    assert cleaned["status"] == "Approved"
    assert cleaned["issue_type"] == "Late Despatch"
    assert cleaned["responsible"] == "Customer"
    assert "order_number" not in cleaned
    assert "stream" not in cleaned


def test_delete_empty_keys_returns_zero() -> None:
    assert delete_on_time_records([], stream="outbound") == {"deleted": 0}
    assert delete_on_time_records(["", "  "], stream="inbound") == {"deleted": 0}


def test_duplicate_upload_message_names_order() -> None:
    message = duplicate_on_time_upload_message("O-2")
    assert "O-2" in message
    assert "not loaded" in message.lower()


def test_row_order_number_reads_dashboard_keys() -> None:
    assert row_order_number({"ORDERNUMBER": "26001900"}, "outbound") == "26001900"
    assert row_order_number({"ID": 88421}, "inbound") == "88421"


def test_on_time_net_excuses_customer_late_orders() -> None:
    summary = apply_on_time_net(
        {"total_orders": 10, "on_time_orders": 8, "late_orders": 2, "on_time_pct": 80.0, "late_pct": 20.0},
        {"A", "B"},
        {"A", "B"},
    )
    assert summary["on_time_net_orders"] == 10
    assert summary["on_time_net_pct"] == 100.0
    assert summary["late_net_orders"] == 0
    assert summary["on_time_customer_excused"] == 2


def test_on_time_net_keeps_quick_late_orders() -> None:
    summary = apply_on_time_net(
        {"total_orders": 10, "on_time_orders": 8, "late_orders": 2, "on_time_pct": 80.0, "late_pct": 20.0},
        {"A", "B"},
        {"A"},
    )
    assert summary["on_time_net_orders"] == 9
    assert summary["on_time_net_pct"] == 90.0
    assert summary["late_net_orders"] == 1


def test_justification_report_headers_are_english() -> None:
    rows = justification_report_headers(
        [{"ORDERNUMBER": "O-1", "NOVEDAD": "Delay", "RESPONSIBLE": "Customer", "OBSERVATION": "Note"}]
    )
    assert rows[0]["Novedad"] == "Delay"
    assert rows[0]["Responsible"] == "Customer"
    assert rows[0]["Observation"] == "Note"
    assert "NOVEDAD" not in rows[0]
    keys = list(rows[0].keys())
    assert keys[-3:] == ["Responsible", "Observation", "Novedad"]


def test_attach_justifications_appends_edit_columns() -> None:
    rows = [{"ORDERNUMBER": "O-1", "COMPANYNAME": "Acme"}]
    attached = attach_justifications(
        "outbound",
        rows,
        justifications={
            "O-1": {
                "issue_type": "Retraso en Asignación de Vehículo",
                "responsible": "Customer",
                "comments": "Delay noted",
            }
        },
    )
    assert attached[0]["NOVEDAD"] == "Retraso en Asignación de Vehículo"
    assert attached[0]["RESPONSIBLE"] == "Customer"
    assert attached[0]["OBSERVATION"] == "Delay noted"
    assert attached[0]["ORDERNUMBER"] == "O-1"


def test_sql_statements_keep_create_table_after_leading_comment() -> None:
    body = """
-- comment
CREATE TABLE IF NOT EXISTS kpi_on_time_novedad (id int);

CREATE INDEX IF NOT EXISTS idx_kpi_on_time_novedad_customer
    ON kpi_on_time_novedad (stream, customer);
"""
    statements = _sql_statements(body)
    assert statements[0].startswith("CREATE TABLE")
    assert "kpi_on_time_novedad" in statements[0]
    assert statements[1].startswith("CREATE INDEX")


def test_sanitize_maps_novedad_and_observation() -> None:
    cleaned = sanitize_on_time_patch(
        {"novedad": "Cliente Modifica Fecha de Entrega", "observation": "Changed by client"}
    )
    assert cleaned["issue_type"] == "Cliente Modifica Fecha de Entrega"
    assert cleaned["comments"] == "Changed by client"
