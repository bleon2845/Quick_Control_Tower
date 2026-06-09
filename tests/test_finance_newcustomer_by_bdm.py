"""Tests for new customer by BDM logic."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_newcustomer_by_bdm import (
    build_newcustomer_by_bdm_records,
    compute_new_customer_metrics_for_period,
)


def _customer_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"name_customer": "A", "bdm": "Alice", "year": 2026, "month": 1, "amount": 100},
            {"name_customer": "B", "bdm": "Alice", "year": 2026, "month": 2, "amount": 50},
            {"name_customer": "A", "bdm": "Alice", "year": 2026, "month": 2, "amount": 20},
            {"name_customer": "C", "bdm": "Bob", "year": 2026, "month": 3, "amount": 80},
            {"name_customer": "B", "bdm": "Alice", "year": 2026, "month": 3, "amount": 10},
        ]
    )


def test_first_month_has_no_new_customers() -> None:
    records = build_newcustomer_by_bdm_records(_customer_df())
    assert all(r["month"] != 1 for r in records)


def test_new_customer_only_without_prior_revenue() -> None:
    df = _customer_df()
    feb = compute_new_customer_metrics_for_period(df, year=2026, month=2)
    assert len(feb) == 1
    assert feb[0]["name_customer"] == "B"
    assert feb[0]["bdm"] == "Alice"
    assert feb[0]["amount"] == 50.0

    mar = compute_new_customer_metrics_for_period(df, year=2026, month=3)
    assert len(mar) == 1
    assert mar[0]["name_customer"] == "C"
    assert mar[0]["bdm"] == "Bob"
    assert mar[0]["amount"] == 80.0
