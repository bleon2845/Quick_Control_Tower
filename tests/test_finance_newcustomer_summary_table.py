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
    assert "Total Count" not in table.columns
    assert "Total Amount" not in table.columns


def test_newcustomer_ytd_display_omits_total_count_amount_columns(monkeypatch) -> None:
    source = pd.DataFrame(
        [
            {
                "BDM": "Alice",
                "Jan 2026 Count": 2,
                "Jan 2026 Amount": 100.0,
                "Feb 2026 Count": 4,
                "Feb 2026 Amount": 200.0,
                "Avg Monthly Count": 2.0,
                "Avg Monthly Amount": 100.0,
                "Accum Count": 2,
                "Accum Amount": 100.0,
            }
        ]
    )
    monkeypatch.setattr(
        "api.app.services.finance.tables_service.build_newcustomer_summary_ytd_table",
        lambda year, month, **kwargs: source,
    )
    from api.app.services.finance.common import FinanceFilterParams
    from api.app.services.finance.tables_service import _newcustomer_ytd_table_df

    display = _newcustomer_ytd_table_df(FinanceFilterParams(year=2026, month=2))
    assert "Total Count" not in display.columns
    assert "Total Amount" not in display.columns
    assert "Accum Count" in display.columns
    assert "Accum Amount" in display.columns
    assert display.iloc[-1]["BDM"] == "TOTAL"
