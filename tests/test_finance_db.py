"""Tests de sincronización quickbooks / primus."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from services.finance_db import (
    QuickbooksSyncResult,
    _quickbooks_record,
    _records_are_income_only,
    find_bol_column,
    insert_new_primus,
    sync_quickbooks_register,
)


def test_find_bol_column_accepts_hash_suffix() -> None:
    df = pd.DataFrame({"BOL#": ["A1"], "BillTo Amount": [100]})
    assert find_bol_column(df) == "BOL#"


def test_quickbooks_record_allows_empty_num() -> None:
    row = pd.Series(
        {
            "Num": "",
            "Entity": "Blue Jay Trucking",
            "Date": "2026-01-01",
            "Transaction Type": "Expense",
            "Amount": 10,
        }
    )
    record = _quickbooks_record(row)
    assert record is not None
    assert record["num"] is None
    assert record["transaction_type"] == "Expense"


def test_quickbooks_record_skips_missing_date() -> None:
    row = pd.Series(
        {
            "Num": "N-1",
            "Entity": "Blue Jay Trucking",
            "Date": "",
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
    assert record["date"] == date(2026, 1, 2)


def test_records_are_income_only() -> None:
    assert _records_are_income_only([{"transaction_type": "Invoice"}]) is True
    assert _records_are_income_only(
        [{"transaction_type": "Invoice"}, {"transaction_type": "Credit Memo"}]
    ) is True
    assert _records_are_income_only(
        [{"transaction_type": "Invoice"}, {"transaction_type": "Expense"}]
    ) is False
    assert _records_are_income_only([]) is False


class _FakeResult:
    def scalar(self) -> int:
        return 0


class _FakeConn:
    def __init__(self, executed: list[tuple[object, object | None]]) -> None:
        self._executed = executed

    def execute(self, sql, params=None):
        self._executed.append((sql, params))
        return _FakeResult()


class _FakeBegin:
    def __init__(self, executed: list[tuple[object, object | None]]) -> None:
        self._executed = executed

    def __enter__(self):
        return _FakeConn(self._executed)

    def __exit__(self, *args):
        return False


class _FakeEngine:
    def __init__(self, executed: list[tuple[object, object | None]]) -> None:
        self._executed = executed

    def begin(self):
        return _FakeBegin(self._executed)


def test_sync_quickbooks_register_replaces_by_date_entity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    consolidated = pd.DataFrame(
        [
            {
                "Date": "2026-06-05",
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
                "Date": "2026-06-05",
                "Transaction Type": "Invoice",
                "Num": "N-1",
                "Name": "Client",
                "Memo/Description": "",
                "Account": "Income",
                "Split": "",
                "Amount": 20,
                "Balance": 0,
                "Entity": "Blue Jay Trucking",
                "Business Line": "FTL",
            },
            {
                "Date": "2026-06-05",
                "Transaction Type": "Invoice",
                "Num": "N-QL",
                "Name": "Client",
                "Memo/Description": "",
                "Account": "Income",
                "Split": "",
                "Amount": 30,
                "Balance": 0,
                "Entity": "Quick Logistics",
                "Business Line": "FTL",
            },
        ]
    )

    executed: list[tuple[object, object | None]] = []
    monkeypatch.setattr(
        "services.finance_db.ensure_finance_registers_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr("services.finance_db.engine", _FakeEngine(executed))

    result = sync_quickbooks_register(consolidated, eng=_FakeEngine(executed))
    assert isinstance(result, QuickbooksSyncResult)
    assert result.inserted == 3
    assert result.deleted_pairs == 2
    assert result.affected_periods == frozenset({(2026, 6)})

    insert_calls = [p for sql, p in executed if p and isinstance(p, list) and "num" in p[0]]
    assert len(insert_calls) >= 1
    inserted_rows = [row for batch in insert_calls for row in batch]
    assert len(inserted_rows) == 3
    assert inserted_rows[0]["num"] == "N-1"
    assert inserted_rows[1]["num"] == "N-1"
    income_deletes = [
        p for _, p in executed if isinstance(p, dict) and "income_types" in p
    ]
    assert income_deletes


def test_sync_mixed_register_deletes_all_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    consolidated = pd.DataFrame(
        [
            {
                "Date": "2026-06-05",
                "Transaction Type": "Invoice",
                "Num": "N-1",
                "Name": "Client",
                "Memo/Description": "",
                "Account": "Income",
                "Split": "",
                "Amount": 50,
                "Balance": 0,
                "Entity": "Blue Jay Trucking",
                "Business Line": "LTL",
            },
            {
                "Date": "2026-06-05",
                "Transaction Type": "Expense",
                "Num": "",
                "Name": "Vendor",
                "Memo/Description": "Fuel",
                "Account": "5031",
                "Split": "",
                "Amount": 12,
                "Balance": 0,
                "Entity": "Blue Jay Trucking",
                "Business Line": "LTL",
            },
        ]
    )
    executed: list[tuple[object, object | None]] = []
    monkeypatch.setattr(
        "services.finance_db.ensure_finance_registers_schema",
        lambda *_a, **_k: None,
    )
    result = sync_quickbooks_register(consolidated, eng=_FakeEngine(executed))
    assert result.inserted == 2
    income_deletes = [
        p for _, p in executed if isinstance(p, dict) and "income_types" in p
    ]
    assert not income_deletes


def test_insert_new_primus_requires_bol() -> None:
    df = pd.DataFrame(
        {
            "BillTo Amount": [1],
            "Current Status": ["READY TO INVOICE"],
            "Mode": ["LTL"],
        }
    )
    with pytest.raises(ValueError, match="BOL#"):
        insert_new_primus(df)


def test_sync_primus_snapshot_replaces_table(monkeypatch: pytest.MonkeyPatch) -> None:
    df = pd.DataFrame(
        {
            "BOL#": ["B-1", "B-2"],
            "BillTo Amount": ["100", "200"],
            "Current Status": ["READY TO INVOICE", "DISPATCHED"],
            "Mode": ["LTL", "LTL"],
        }
    )

    executed: list[tuple[object, object | None]] = []

    class FakeConn:
        def execute(self, sql, params=None):
            executed.append((sql, params))
            return None

    class FakeBegin:
        def __enter__(self):
            return FakeConn()

        def __exit__(self, *args):
            return False

    class FakeEngine:
        def begin(self):
            return FakeBegin()

        def connect(self):
            class _Ctx:
                def __enter__(self):
                    return FakeConn()

                def __exit__(self, *args):
                    return False

            return _Ctx()

    monkeypatch.setattr(
        "services.finance_db.ensure_finance_registers_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr("services.finance_db.engine", FakeEngine())

    from services.finance_db import sync_primus_snapshot

    count = sync_primus_snapshot(df, eng=FakeEngine())
    assert count == 2
    sql_texts = " ".join(str(sql) for sql, _ in executed).lower()
    assert "truncate table primus" in sql_texts
    assert "finance_snapshot_meta" in sql_texts
