"""Tests for new customer summary by BDM."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_newcustomer_summary import (
    build_summary_records_for_period,
)


def test_build_summary_records_for_period_computes_mom_pcts() -> None:
    detail = pd.DataFrame(
        [
            {
                "name_customer": "A",
                "bdm": "Alice",
                "year": 2026,
                "month": 2,
                "amount": 100.0,
            },
            {
                "name_customer": "B",
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "amount": 150.0,
            },
            {
                "name_customer": "C",
                "bdm": "Bob",
                "year": 2026,
                "month": 3,
                "amount": 80.0,
            },
        ]
    )
    mar = build_summary_records_for_period(detail, year=2026, month=3)
    alice = next(row for row in mar if row["bdm"] == "ALICE")
    bob = next(row for row in mar if row["bdm"] == "BOB")
    assert alice["new_customers_count"] == 1
    assert alice["amount"] == 150.0
    assert alice["customers_pct_mom"] == 0.0
    assert alice["amount_pct_mom"] == 50.0
    assert bob["new_customers_count"] == 1
    assert bob["amount_pct_mom"] is None
