"""Tests for new customer summary YTD table columns."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_newcustomer_summary import (
    build_newcustomer_summary_ytd_table,
)


def test_build_newcustomer_summary_ytd_table_avg_and_accum(monkeypatch) -> None:
    long_df = pd.DataFrame(
        [
            {
                "bdm": "Alice",
                "year": 2026,
                "month": 1,
                "new_customers_count": 2,
                "amount": 100.0,
                "customers_pct_mom": None,
                "amount_pct_mom": None,
            },
            {
                "bdm": "Alice",
                "year": 2026,
                "month": 2,
                "new_customers_count": 4,
                "amount": 200.0,
                "customers_pct_mom": 100.0,
                "amount_pct_mom": 100.0,
            },
            {
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "new_customers_count": 1,
                "amount": 50.0,
                "customers_pct_mom": -75.0,
                "amount_pct_mom": -75.0,
            },
        ]
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.load_newcustomer_summary_long",
        lambda **kwargs: long_df,
    )
    table = build_newcustomer_summary_ytd_table(2026, 3)
    assert table.loc[0, "Avg Monthly Count"] == 3.0
    assert table.loc[0, "Avg Monthly Amount"] == 150.0
    assert table.loc[0, "Accum Count"] == 6
    assert table.loc[0, "Accum Amount"] == 300.0
