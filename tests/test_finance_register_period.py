"""Filtro de registro consolidado por mes de análisis."""

from __future__ import annotations

import pandas as pd

from services.finance_business_line import BUSINESS_LINE_PENDING
from services.finance_register_income import (
    filter_register_for_period,
    pending_review_for_period,
)


def test_filter_register_for_period() -> None:
    df = pd.DataFrame(
        {
            "Date": ["2026-01-15", "2026-02-10"],
            "Amount": [100, 200],
        }
    )
    filtered = filter_register_for_period(df, year=2026, month=1)
    assert len(filtered) == 1
    assert float(filtered.iloc[0]["Amount"]) == 100


def test_pending_review_for_period() -> None:
    df = pd.DataFrame(
        {
            "Date": ["2026-03-01", "2026-03-02", "2026-04-01"],
            "Num": ["1", "2", "3"],
            "Name": ["A", "B", "C"],
            "Memo/Description": ["m1", "m2", "m3"],
            "Amount": [100, 200, 300],
            "Entity": ["Blue Jay Trucking"] * 3,
            "Business Line": ["LTL", BUSINESS_LINE_PENDING, BUSINESS_LINE_PENDING],
        }
    )
    pending = pending_review_for_period(df, year=2026, month=3)
    assert len(pending) == 1
    assert pending.iloc[0]["Num"] == "2"
    assert float(pending.iloc[0]["Amount"]) == 200


def test_pending_review_ignores_expense_rows() -> None:
    df = pd.DataFrame(
        {
            "Date": ["2026-03-01", "2026-03-02"],
            "Num": ["1", ""],
            "Name": ["A", "Vendor"],
            "Memo/Description": ["m1", "fuel"],
            "Amount": [100, 40],
            "Entity": ["Blue Jay Trucking", "Blue Jay Trucking"],
            "Business Line": [BUSINESS_LINE_PENDING, BUSINESS_LINE_PENDING],
            "Transaction Type": ["Invoice", "Expense"],
        }
    )
    pending = pending_review_for_period(df, year=2026, month=3)
    assert len(pending) == 1
    assert pending.iloc[0]["Num"] == "1"
