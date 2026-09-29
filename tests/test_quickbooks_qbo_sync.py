"""Tests for QBO daily sync windows and register mapping."""

from __future__ import annotations

from datetime import date

import pandas as pd

from services.finance_quickbooks_qbo_mapper import qbo_detail_to_register_rows
from services.finance_quickbooks_sync_window import quickbooks_qbo_sync_windows
from services.finance_register_income import filter_income_register_rows


def test_windows_current_month_only_after_day_10() -> None:
    windows = quickbooks_qbo_sync_windows(date(2026, 9, 28))
    assert windows == ((date(2026, 9, 1), date(2026, 9, 28)),)


def test_windows_include_previous_month_on_first_of_month() -> None:
    windows = quickbooks_qbo_sync_windows(date(2026, 10, 1))
    assert windows == (
        (date(2026, 9, 1), date(2026, 9, 30)),
        (date(2026, 10, 1), date(2026, 10, 1)),
    )


def test_windows_include_previous_month_until_day_10() -> None:
    windows = quickbooks_qbo_sync_windows(date(2026, 10, 10))
    assert windows == (
        (date(2026, 9, 1), date(2026, 9, 30)),
        (date(2026, 10, 1), date(2026, 10, 10)),
    )


def test_windows_drop_previous_month_after_day_10() -> None:
    windows = quickbooks_qbo_sync_windows(date(2026, 10, 11))
    assert windows == ((date(2026, 10, 1), date(2026, 10, 11)),)


def test_qbo_detail_maps_expense_without_num() -> None:
    rows = qbo_detail_to_register_rows(
        [
            {
                "row_type": "Data",
                "txn_date": date(2026, 9, 3),
                "transaction_type": "Expense",
                "num": None,
                "name": "Vendor",
                "memo_description": "Fuel",
                "account": "5031 Vehicle Gas & Fuel",
                "split": "1000 Checking",
                "amount": 120.0,
                "balance": 120.0,
                "entity": "Blue Jay Trucking",
            }
        ]
    )
    assert len(rows) == 1
    assert rows[0]["Num"] is None
    assert rows[0]["Transaction Type"] == "Expense"
    assert rows[0]["Date"] == date(2026, 9, 3)


def test_qbo_detail_maps_blank_num_to_none() -> None:
    rows = qbo_detail_to_register_rows(
        [
            {
                "row_type": "Data",
                "txn_date": date(2026, 9, 3),
                "transaction_type": "Expense",
                "num": "  ",
                "name": "Vendor",
                "memo_description": "Fuel",
                "account": "5031 Vehicle Gas & Fuel",
                "split": "1000 Checking",
                "amount": 120.0,
                "balance": 120.0,
                "entity": "Blue Jay Trucking",
            }
        ]
    )
    assert rows[0]["Num"] is None


def test_filter_income_register_rows_keeps_invoices() -> None:
    df = pd.DataFrame(
        [
            {"Transaction Type": "Invoice", "Amount": 10},
            {"Transaction Type": "Bill", "Amount": 5},
            {"Transaction Type": "Expense", "Amount": 2},
        ]
    )
    filtered = filter_income_register_rows(df)
    assert list(filtered["Transaction Type"]) == ["Invoice"]
