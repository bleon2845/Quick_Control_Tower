"""Tests for Customers Summary from quickbooks_customer_bl_analytics."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_bl_lines import BL_FTL, BL_LTL, BL_TRANSFER, canonical_bl_name
from services.finance_business_line import (
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_TRANSFER,
    BUSINESS_LINE_WAREHOUSE_LEASING,
)
from services.finance_customer_summary import (
    align_customer_counts,
    avg_revenue_matrix,
    build_customer_bl_count_heatmap,
    build_customer_count_heatmap,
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


def test_build_customer_count_heatmap_counts_and_mom_growth() -> None:
    df = pd.DataFrame(
        [
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 100.0},
            {"name_customer": "Beta", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 200.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 2, "amount": 150.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 3, "amount": 180.0},
            {"name_customer": "Beta", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 3, "amount": 90.0},
            {"name_customer": "Zero", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 3, "amount": -40.0},
            {"name_customer": "Gamma", "bdm": "Alice", "business_line": BUSINESS_LINE_PENDING, "year": 2026, "month": 1, "amount": 999.0},
            {"name_customer": "LtlCo", "bdm": "Bob", "business_line": BL_LTL, "year": 2026, "month": 1, "amount": 50.0},
        ]
    )
    bl_labels, months, counts, growth, amounts = build_customer_count_heatmap(
        df, year=2026, through_month=3
    )
    assert months == ["Jan 2026", "Feb 2026", "Mar 2026"]
    assert BL_TRANSFER in bl_labels
    assert BL_LTL in bl_labels
    transfer = counts[bl_labels.index(BL_TRANSFER)]
    transfer_growth = growth[bl_labels.index(BL_TRANSFER)]
    transfer_amounts = amounts[bl_labels.index(BL_TRANSFER)]
    assert transfer == [2, 1, 2]
    assert transfer_growth[0] is None
    assert transfer_growth[1] == -50.0
    assert transfer_growth[2] == 100.0
    assert transfer_amounts == [300.0, 150.0, 270.0]
    assert avg_revenue_matrix([transfer_amounts], [transfer]) == [[150.0, 150.0, 135.0]]
    ltl = counts[bl_labels.index(BL_LTL)]
    assert ltl == [1, 0, 0]


def test_build_customer_bl_count_heatmap_buckets_customers_by_bl_count() -> None:
    df = pd.DataFrame(
        [
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 100.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_FTL, "year": 2026, "month": 1, "amount": 50.0},
            {"name_customer": "Beta", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 200.0},
            {"name_customer": "LtlCo", "bdm": "Bob", "business_line": BL_LTL, "year": 2026, "month": 1, "amount": 50.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 2, "amount": 150.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 3, "amount": 180.0},
            {"name_customer": "Beta", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 3, "amount": 90.0},
            {"name_customer": "Zero", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 3, "amount": -40.0},
            {"name_customer": "Gamma", "bdm": "Alice", "business_line": BUSINESS_LINE_PENDING, "year": 2026, "month": 1, "amount": 999.0},
        ]
    )
    labels, months, counts, growth = build_customer_bl_count_heatmap(
        df, year=2026, through_month=3
    )
    assert months == ["Jan 2026", "Feb 2026", "Mar 2026"]
    assert labels[0] == "1 Business Line"
    assert labels[1] == "2 Business Lines"
    one_bl = counts[labels.index("1 Business Line")]
    two_bl = counts[labels.index("2 Business Lines")]
    one_growth = growth[labels.index("1 Business Line")]
    assert one_bl == [2, 1, 2]
    assert two_bl == [1, 0, 0]
    assert one_growth[0] is None
    assert one_growth[1] == -50.0
    assert one_growth[2] == 100.0
    assert labels[-1] == "Total"
    assert counts[-1] == [3, 1, 2]
    assert growth[-1][0] is None
    assert growth[-1][1] == pytest.approx(-200.0 / 3.0)
    assert growth[-1][2] == 100.0
    assert BL_TRANSFER not in labels
    assert BL_FTL not in labels


def test_align_customer_counts_matches_invoice_heatmap_axes() -> None:
    aligned = align_customer_counts(
        bl_labels=["TRANSFER", "LTL", "FTL"],
        months=["Jan 2026", "Feb 2026"],
        count_bls=["LTL", "TRANSFER"],
        count_months=["Feb 2026", "Jan 2026"],
        count_matrix=[[3, 1], [4, 2]],
    )
    assert aligned == [[2, 4], [1, 3], [0, 0]]
