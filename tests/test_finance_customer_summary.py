"""Tests for Customers Summary from quickbooks_customer_bl_analytics."""

from __future__ import annotations

import pandas as pd

from services.finance_bl_lines import BL_FTL, BL_LTL, BL_TRANSFER, canonical_bl_name
from services.finance_business_line import (
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_TRANSFER,
    BUSINESS_LINE_WAREHOUSE_LEASING,
)
from services.finance_customer_summary import (
    build_customer_summary_pivot_df,
    customer_bl_count_card_metrics,
    filter_customer_bl_analytics,
)


def _sample_long_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BUSINESS_LINE_TRANSFER,
                "year": 2026,
                "month": 6,
                "amount": 1000.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 2,
                "amount": 500.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "business_line": BL_LTL,
                "year": 2026,
                "month": 1,
                "amount": 800.0,
            },
            {
                "name_customer": "Gamma",
                "bdm": "Alice",
                "business_line": BUSINESS_LINE_PENDING,
                "year": 2026,
                "month": 1,
                "amount": 999.0,
            },
        ]
    )


def test_canonical_bl_name_maps_transfer_display_name() -> None:
    assert canonical_bl_name("Transfer") == BL_TRANSFER


def test_filter_customer_bl_analytics_transfer_filter_matches_display_name() -> None:
    filtered = filter_customer_bl_analytics(
        _sample_long_df(),
        year=2026,
        month=6,
        business_line=BL_TRANSFER,
    )
    assert len(filtered) == 1
    assert filtered.iloc[0]["name_customer"] == "Acme"


def test_build_customer_summary_pivot_df_has_month_columns() -> None:
    pivot = build_customer_summary_pivot_df(_sample_long_df())
    assert "Jun 2026" in pivot.columns
    assert "Feb 2026" in pivot.columns
    assert "Total" in pivot.columns
    assert list(pivot.columns[:4]) == [
        "Name Customer",
        "BDM",
        "ASSIGNED BDM",
        "Business Line",
    ]


def test_customer_bl_count_card_titles() -> None:
    metrics = customer_bl_count_card_metrics(_sample_long_df())
    assert metrics["1 Business Line"] == 1.0
    assert metrics["2 Business Lines"] == 1.0


def test_customer_summary_pivot_for_display_adds_dollar_prefix() -> None:
    from services.finance_customer_summary import customer_summary_pivot_for_display

    pivot = build_customer_summary_pivot_df(_sample_long_df())
    display = customer_summary_pivot_for_display(pivot)
    assert str(display.iloc[0]["Total"]).startswith("$ ")


def test_filter_customer_bl_analytics_by_bdm() -> None:
    filtered = filter_customer_bl_analytics(_sample_long_df(), bdm="Bob")
    assert len(filtered) == 1
    assert filtered.iloc[0]["name_customer"] == "Beta"
