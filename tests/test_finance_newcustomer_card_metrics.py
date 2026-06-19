"""Tests for new-customer BDM card metrics."""

from __future__ import annotations

import pandas as pd

from services.finance_newcustomer_gauges import newcustomer_bdm_card_metrics


def test_newcustomer_bdm_card_metrics_uses_distinct_ytd_customers(
    monkeypatch,
) -> None:
    summary_df = pd.DataFrame(
        [
            {
                "bdm": "CORPORATIVO",
                "year": 2026,
                "month": 1,
                "new_customers_count": 5,
                "amount": 1000.0,
                "customers_pct_mom": None,
                "amount_pct_mom": None,
            },
            {
                "bdm": "CORPORATIVO",
                "year": 2026,
                "month": 2,
                "new_customers_count": 16,
                "amount": 2000.0,
                "customers_pct_mom": None,
                "amount_pct_mom": None,
            },
        ]
    )
    detail_df = pd.DataFrame(
        [
            {
                "name_customer": "Alpha",
                "bdm": "CORPORATIVO",
                "year": 2026,
                "month": 1,
                "amount": 1000.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "CORPORATIVO",
                "year": 2026,
                "month": 2,
                "amount": 2000.0,
            },
        ]
    )

    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.load_newcustomer_summary_long",
        lambda **_: summary_df,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.load_newcustomer_by_bdm_long",
        lambda **_: detail_df,
    )

    metrics = newcustomer_bdm_card_metrics(2026, 2)
    assert int(metrics.loc["CORPORATIVO", "accum_count"]) == 2
    assert float(metrics.loc["CORPORATIVO", "accum_amount"]) == 3000.0
