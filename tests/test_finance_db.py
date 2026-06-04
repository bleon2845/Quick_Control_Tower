"""Tests de claves y filtrado incremental (quickbooks / primus)."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_db import (
    _quickbooks_record,
    find_bol_column,
    insert_new_primus,
    insert_new_quickbooks,
)


def test_find_bol_column_accepts_hash_suffix() -> None:
    df = pd.DataFrame({"BOL#": ["A1"], "BillTo Amount": [100]})
    assert find_bol_column(df) == "BOL#"


def test_quickbooks_record_skips_empty_num() -> None:
    row = pd.Series(
        {
            "Num": "",
            "Entity": "Blue Jay Trucking",
            "Date": "2026-01-01",
            "Amount": 10,
        }
    )
    assert _quickbooks_record(row) is None


def test_quickbooks_record_normalizes_float_num() -> None:
    row = pd.Series(
        {
            "Num": 12345.0,
            "Entity": "Quick Logistics",
            "Date": "2026-01-02",
            "Transaction Type": "Invoice",
            "Name": "Test",
            "Memo/Description": "",
            "Account": "Income",
            "Split": "",
            "Amount": 100.5,
            "Balance": 0,
            "Business Line": "LTL",
        }
    )
    record = _quickbooks_record(row)
    assert record is not None
    assert record["num"] == "12345"
    assert record["entity"] == "Quick Logistics"
    assert record["business_line"] == "LTL"


def test_insert_new_quickbooks_only_new_nums(monkeypatch: pytest.MonkeyPatch) -> None:
    consolidated = pd.DataFrame(
        [
            {
                "Date": "2026-03-01",
                "Transaction Type": "Invoice",
                "Num": "N-1",
                "Name": "Client",
                "Memo/Description": "LTL",
                "Account": "Income",
                "Split": "",
                "Amount": 50,
                "Balance": 0,
                "Entity": "Blue Jay Trucking",
                "Business Line": "LTL",
            },
            {
                "Date": "2026-03-02",
                "Transaction Type": "Invoice",
                "Num": "N-EXISTING",
                "Name": "Client",
                "Memo/Description": "",
                "Account": "Income",
                "Split": "",
                "Amount": 20,
                "Balance": 0,
                "Entity": "Quick Logistics",
                "Business Line": "FTL",
            },
        ]
    )

    executed: list[dict] = []

    class FakeConn:
        def execute(self, _sql, params=None):
            if params:
                executed.append(params)

    class FakeBegin:
        def __enter__(self):
            return FakeConn()

        def __exit__(self, *args):
            return False

    class FakeEngine:
        def connect(self):
            class Ctx:
                def __enter__(self):
                    return FakeConn()

                def __exit__(self, *args):
                    return False

            return Ctx()

        def begin(self):
            return FakeBegin()

    monkeypatch.setattr(
        "services.finance_db.ensure_finance_registers_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.finance_db._existing_quickbooks_nums",
        lambda _eng: {"N-EXISTING"},
    )
    monkeypatch.setattr("services.finance_db.engine", FakeEngine())

    count = insert_new_quickbooks(consolidated, eng=FakeEngine())
    assert count == 1
    assert executed[0]["num"] == "N-1"


def test_insert_new_primus_requires_bol() -> None:
    df = pd.DataFrame({"BillTo Amount": [1], "Current Status": ["READY TO INVOICE"]})
    with pytest.raises(ValueError, match="BOL#"):
        insert_new_primus(df)
