"""Tests for quotes summary table and top-profit helpers."""

from __future__ import annotations

import pandas as pd

from services.finance_bl_lines import BL_DRAYAGE, BL_FTL
from services.finance_quotes import (
    build_quotes_status_summary,
    build_quotes_top_profit_display,
    customer_filter_options,
    filter_quotes_consolidated,
    quotes_for_display,
)


def _sample_quotes_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "business_line": BL_DRAYAGE,
                "year": 2026,
                "month": 6,
                "customer": "Corporative Customer",
                "bdm": "Alice",
                "email_subject": "Drayage quote A",
                "rate": 1000,
                "cost": 800,
                "profit": 200,
                "profit_pct": 20.0,
                "status": "Won",
            },
            {
                "business_line": BL_FTL,
                "year": 2026,
                "month": 6,
                "customer": "corporative customer",
                "bdm": "Bob",
                "email_subject": "FTL quote B",
                "rate": 500,
                "cost": 400,
                "profit": 100,
                "profit_pct": 20.0,
                "status": "Pending",
            },
            {
                "business_line": BL_FTL,
                "year": 2026,
                "month": 6,
                "customer": "Gamma",
                "bdm": "Bob",
                "email_subject": "FTL quote C",
                "rate": 300,
                "cost": 250,
                "profit": 50,
                "profit_pct": 16.7,
                "status": "Lost",
            },
        ]
    )


def test_customer_filter_options_deduplicates_case() -> None:
    options = customer_filter_options(_sample_quotes_df())
    assert options.count("All") == 1
    assert len([opt for opt in options if opt.lower() == "corporative customer"]) == 1


def test_filter_quotes_customer_case_insensitive() -> None:
    filtered = filter_quotes_consolidated(
        _sample_quotes_df(),
        customer="corporative customer",
    )
    assert len(filtered) == 2


def test_build_quotes_status_summary_has_total_row() -> None:
    rows = build_quotes_status_summary(_sample_quotes_df())
    assert len(rows) == 3
    assert rows[0].bl_label == "Drayage"
    assert rows[1].bl_label == "FTL"
    assert rows[2].bl_label == "TOTAL"
    assert rows[2].is_total is True
    assert rows[2].won.qty == 1
    assert rows[2].pending.qty == 1
    assert rows[2].lost.qty == 1
    assert rows[2].won.rate_usd == 1000.0
    assert rows[2].pending.rate_usd == 500.0


def test_quotes_for_display_keeps_numeric_export_columns() -> None:
    display = quotes_for_display(_sample_quotes_df())
    assert pd.api.types.is_numeric_dtype(display["Cost"])
    assert pd.api.types.is_numeric_dtype(display["Rate"])
    assert pd.api.types.is_numeric_dtype(display["Profit"])
    assert pd.api.types.is_numeric_dtype(display["% Profit"])
    assert display.iloc[0]["Rate"] == 1000.0
    assert display.iloc[0]["% Profit"] == 20.0


def test_build_quotes_top_profit_display_pending_only() -> None:
    display = build_quotes_top_profit_display(
        _sample_quotes_df(),
        year=2026,
        month=6,
        limit=10,
    )
    assert len(display) == 2
    assert display.iloc[0]["Business Line"] == "FTL"
    assert display.iloc[0]["Status"] == "Pending"
    assert display.iloc[-1]["Business Line"] == "TOTAL"
    assert display.iloc[-1]["Profit"] == "100"
    assert display.iloc[-1]["Rate"] == "500"
