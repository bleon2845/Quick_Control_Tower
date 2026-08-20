"""Tests for customer inactive BL snapshot."""

from __future__ import annotations

import pandas as pd

from services.finance_bl_lines import BL_FTL, BL_LTL
from services.finance_customer_inactive_bl import (
    build_customer_inactive_bl_records,
    customer_inactive_bl_for_display,
)
from utils.formatters import format_number


def test_build_customer_inactive_bl_records(monkeypatch) -> None:
    long_df = pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 5,
                "amount": 1000.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_LTL,
                "year": 2026,
                "month": 5,
                "amount": 500.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 5,
                "amount": 800.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 6,
                "amount": 0.0,
            },
            {
                "name_customer": "Gamma",
                "bdm": "Alice",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 6,
                "amount": 200.0,
            },
        ]
    )

    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.ensure_customer_bl_analytics_populated",
        lambda **_: None,
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.load_customer_bl_analytics_long",
        lambda **_: long_df,
    )

    records = build_customer_inactive_bl_records(year=2026, month=6)
    keys = {(r["name_customer"], r["bdm"], r["business_line"]) for r in records}
    assert ("Acme", "Alice", BL_FTL) in keys
    assert ("Acme", "Alice", BL_LTL) in keys
    assert ("Beta", "Bob", BL_FTL) in keys
    assert ("Gamma", "Alice", BL_FTL) not in keys

    acme_ftl = next(
        r for r in records if r["name_customer"] == "Acme" and r["business_line"] == BL_FTL
    )
    assert float(acme_ftl["prior_month_amount"]) == 1000.0


def test_customer_inactive_bl_for_display_priority_order(monkeypatch) -> None:
    df = pd.DataFrame(
        [
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "assigned_bdm": "Bob",
                "business_line": BL_FTL,
                "analysis_year": 2026,
                "analysis_month": 6,
                "prior_month_amount": 0.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "assigned_bdm": "Alice",
                "business_line": BL_LTL,
                "analysis_year": 2026,
                "analysis_month": 6,
                "prior_month_amount": 0.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "assigned_bdm": "Alice",
                "business_line": BL_FTL,
                "analysis_year": 2026,
                "analysis_month": 6,
                "prior_month_amount": 0.0,
            },
        ]
    )
    long_df = pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 5,
                "amount": 1000.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_LTL,
                "year": 2026,
                "month": 5,
                "amount": 500.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "business_line": BL_FTL,
                "year": 2026,
                "month": 5,
                "amount": 800.0,
            },
        ]
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.ensure_customer_bl_analytics_populated",
        lambda **_: None,
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.load_customer_bl_analytics_long",
        lambda **_: long_df,
    )

    display = customer_inactive_bl_for_display(df)
    assert list(display.columns) == [
        "Priority",
        "Name Customer",
        "BDM",
        "ASSIGNED BDM",
        "Business Line",
        "Prior Month Amount",
    ]
    assert list(display["Priority"]) == [1, 2, 3]
    assert display.iloc[0]["Name Customer"] == "Acme"
    assert display.iloc[0]["ASSIGNED BDM"] == "Alice"
    assert display.iloc[0]["Business Line"] == BL_FTL
    assert display.iloc[0]["Prior Month Amount"] == format_number(1000.0, decimals=0)


def test_filter_customer_inactive_bl() -> None:
    from services.finance_customer_inactive_bl import filter_customer_inactive_bl

    df = pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "business_line": BL_FTL,
                "analysis_year": 2026,
                "analysis_month": 6,
                "prior_month_amount": 100.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "business_line": BL_LTL,
                "analysis_year": 2026,
                "analysis_month": 6,
                "prior_month_amount": 50.0,
            },
        ]
    )
    filtered = filter_customer_inactive_bl(df, bdm="Bob")
    assert len(filtered) == 1
    assert filtered.iloc[0]["name_customer"] == "Beta"
