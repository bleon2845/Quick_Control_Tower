"""Tests for QBO extract vs uploaded register matching."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from scripts.compare_qbo_extract_vs_upload import _compare_rows


def test_compare_rows_matches_and_uniques() -> None:
    qbo = [
        {
            "entity": "Blue Jay Trucking",
            "txn_date": date(2026, 9, 2),
            "num": "1001",
            "name": "ACME",
            "transaction_type": "Invoice",
            "account": "4000 Sales",
            "memo_description": "QBO",
            "amount": Decimal("10.00"),
        },
        {
            "entity": "Blue Jay Trucking",
            "txn_date": date(2026, 9, 3),
            "num": "1002",
            "name": "Only QBO",
            "transaction_type": "Invoice",
            "account": "4000 Sales",
            "memo_description": "new",
            "amount": Decimal("5.00"),
        },
    ]
    upload = [
        {
            "entity": "Blue Jay Trucking",
            "txn_date": date(2026, 9, 2),
            "num": "1001",
            "name": "ACME",
            "transaction_type": "Invoice",
            "account": "4000 Sales",
            "memo_description": "file",
            "amount": Decimal("10.00"),
        },
        {
            "entity": "Blue Jay Trucking",
            "txn_date": date(2026, 9, 4),
            "num": "1003",
            "name": "Only file",
            "transaction_type": "Invoice",
            "account": "4000 Sales",
            "memo_description": "old",
            "amount": Decimal("7.00"),
        },
    ]
    rows = _compare_rows(qbo, upload, year=2026, month=9)
    statuses = {row["match_status"] for row in rows}
    assert statuses == {"MATCHED", "ONLY_QBO", "ONLY_UPLOAD"}
    matched = next(row for row in rows if row["match_status"] == "MATCHED")
    assert matched["amount_delta"] == Decimal("0.00")
    assert matched["qbo_memo"] == "QBO"
    assert matched["upload_memo"] == "file"
