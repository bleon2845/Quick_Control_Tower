"""Tests del mapper de reportes QuickBooks Online."""

from __future__ import annotations

from datetime import date

from services.finance_quickbooks_qbo_mapper import flatten_quickbooks_report
from services.quickbooks_config import REPORT_PROFIT_AND_LOSS, REPORT_PROFIT_AND_LOSS_DETAIL

_START = date(2026, 1, 1)
_END = date(2026, 1, 31)


def test_flatten_profit_and_loss_by_month() -> None:
    report = {
        "Columns": {
            "Column": [
                {"ColTitle": ""},
                {"ColTitle": "Jan 2026"},
                {"ColTitle": "Total"},
            ]
        },
        "Rows": {
            "Row": [
                {
                    "type": "Section",
                    "Header": {"ColData": [{"value": "Income"}]},
                    "Rows": {
                        "Row": [
                            {
                                "type": "Data",
                                "ColData": [
                                    {"value": "501010 Freight"},
                                    {"value": "1,250.00"},
                                    {"value": "1,250.00"},
                                ],
                            }
                        ]
                    },
                }
            ]
        },
    }
    rows = flatten_quickbooks_report(
        report,
        entity="Blue Jay Trucking",
        realm_id="123",
        report_name=REPORT_PROFIT_AND_LOSS,
        start_date=_START,
        end_date=_END,
    )
    assert len(rows) == 2
    january = next(row for row in rows if row["period_label"] == "Jan 2026")
    assert january["account"] == "501010 Freight"
    assert january["amount"] == 1250.0
    assert january["entity"] == "Blue Jay Trucking"


def test_flatten_profit_and_loss_detail_inherits_account() -> None:
    report = {
        "Columns": {
            "Column": [
                {"ColTitle": "Date"},
                {"ColTitle": "Transaction Type"},
                {"ColTitle": "Num"},
                {"ColTitle": "Name"},
                {"ColTitle": "Memo/Description"},
                {"ColTitle": "Split"},
                {"ColTitle": "Amount"},
                {"ColTitle": "Balance"},
            ]
        },
        "Rows": {
            "Row": [
                {
                    "type": "Section",
                    "Header": {"ColData": [{"value": "501010 Freight"}]},
                    "Rows": {
                        "Row": [
                            {
                                "type": "Data",
                                "ColData": [
                                    {"value": "2026-01-15", "id": "txn-1"},
                                    {"value": "Invoice"},
                                    {"value": "1001"},
                                    {"value": "Acme"},
                                    {"value": "Freight"},
                                    {"value": "Accounts Receivable"},
                                    {"value": "1,250.00"},
                                    {"value": "1,250.00"},
                                ],
                            }
                        ]
                    },
                }
            ]
        },
    }
    rows = flatten_quickbooks_report(
        report,
        entity="Quick Logistics",
        realm_id="456",
        report_name=REPORT_PROFIT_AND_LOSS_DETAIL,
        start_date=_START,
        end_date=_END,
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["account"] == "501010 Freight"
    assert row["txn_date"] == date(2026, 1, 15)
    assert row["transaction_type"] == "Invoice"
    assert row["num"] == "1001"
    assert row["name"] == "Acme"
    assert row["memo_description"] == "Freight"
    assert row["split"] == "Accounts Receivable"
    assert row["amount"] == 1250.0
    assert row["qbo_txn_id"] == "txn-1"


def test_flatten_empty_report() -> None:
    rows = flatten_quickbooks_report(
        {},
        entity="Blue Jay Trucking",
        realm_id="123",
        report_name=REPORT_PROFIT_AND_LOSS,
        start_date=_START,
        end_date=_END,
    )
    assert rows == []
