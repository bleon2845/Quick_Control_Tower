"""Tests de sincronización quickbooks / primus."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from services.finance_db import (
    QuickbooksSyncResult,
    _quickbooks_record,
    find_bol_column,
    insert_new_primus,
    sync_quickbooks_register,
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

    monkeypatch.setattr(
        "services.finance_db.ensure_finance_registers_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr("services.finance_db.engine", FakeEngine())

    result = sync_quickbooks_register(consolidated, eng=FakeEngine())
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
