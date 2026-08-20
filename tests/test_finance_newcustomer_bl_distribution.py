"""Tests for new-customer business-line distribution."""

from __future__ import annotations

import pandas as pd

from services.finance_newcustomer_bl_distribution import (
    aggregate_bl_count_buckets,
    build_newcustomer_bl_distribution_records,
    filter_newcustomer_bl_distribution,
)


def _sample_newcustomer_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name_customer": "Alpha",
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "amount": 100.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "year": 2026,
                "month": 3,
                "amount": 200.0,
            },
        ]
    )


def _sample_customer_bl_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name_customer": "Alpha",
                "bdm": "Alice",
                "business_line": "LTL",
                "year": 2026,
                "month": 3,
                "amount": 100.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "business_line": "LTL",
                "year": 2026,
                "month": 3,
                "amount": 120.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "business_line": "FTL",
                "year": 2026,
                "month": 3,
                "amount": 80.0,
            },
        ]
    )


def test_build_newcustomer_bl_distribution_matches_catalog_spelling() -> None:
    newcustomer_df = pd.DataFrame(
        [
            {
                "name_customer": "BENAT",
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "amount": 100.0,
            }
        ]
    )
    customer_bl_df = pd.DataFrame(
        [
            {
                "name_customer": "BeNat",
                "bdm": "Alice",
                "business_line": "LTL",
                "year": 2026,
                "month": 3,
                "amount": 100.0,
            }
        ]
    )
    records = build_newcustomer_bl_distribution_records(
        newcustomer_df=newcustomer_df,
        customer_bl_df=customer_bl_df,
        periods=[(2026, 3)],
    )
    assert records[0]["business_line_count"] == 1
    assert records[0]["business_lines"] == "LTL"


def test_build_newcustomer_bl_distribution_records_counts_lines() -> None:
    records = build_newcustomer_bl_distribution_records(
        newcustomer_df=_sample_newcustomer_df(),
        customer_bl_df=_sample_customer_bl_df(),
        periods=[(2026, 3)],
    )
    assert len(records) == 2
    alpha = next(item for item in records if item["name_customer"] == "Alpha")
    beta = next(item for item in records if item["name_customer"] == "Beta")
    assert alpha["business_line_count"] == 1
    assert beta["business_line_count"] == 2
    assert "LTL" in alpha["business_lines"]
    assert "LTL" in beta["business_lines"] and "FTL" in beta["business_lines"]


def test_build_newcustomer_bl_distribution_excludes_pending_and_leasing() -> None:
    new_df = pd.DataFrame(
        [
            {
                "name_customer": "Gamma",
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "amount": 100.0,
            }
        ]
    )
    bl_df = pd.DataFrame(
        [
            {
                "name_customer": "Gamma",
                "bdm": "Alice",
                "business_line": "LTL",
                "year": 2026,
                "month": 3,
                "amount": 100.0,
            },
            {
                "name_customer": "Gamma",
                "bdm": "Alice",
                "business_line": "Pending Review",
                "year": 2026,
                "month": 3,
                "amount": 50.0,
            },
            {
                "name_customer": "Gamma",
                "bdm": "Alice",
                "business_line": "Warehouse Leasing",
                "year": 2026,
                "month": 3,
                "amount": 25.0,
            },
        ]
    )
    records = build_newcustomer_bl_distribution_records(
        newcustomer_df=new_df,
        customer_bl_df=bl_df,
        periods=[(2026, 3)],
    )
    assert len(records) == 1
    assert records[0]["business_line_count"] == 1
    assert records[0]["business_lines"] == "LTL"


def test_aggregate_bl_count_buckets_and_filters() -> None:
    detail = pd.DataFrame(
        [
            {
                "name_customer": "Alpha",
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "business_line_count": 1,
                "business_lines": "LTL",
                "new_customer_amount": 100.0,
            },
            {
                "name_customer": "Beta",
                "bdm": "Bob",
                "year": 2026,
                "month": 3,
                "business_line_count": 2,
                "business_lines": "LTL, FTL",
                "new_customer_amount": 200.0,
            },
        ]
    )
    filtered = filter_newcustomer_bl_distribution(
        detail,
        year=2026,
        month=3,
        bdm="Bob",
    )
    assert len(filtered) == 1
    summary = aggregate_bl_count_buckets(filtered)
    assert int(summary.loc[summary["business_line_count"] == 2, "customer_count"].iloc[0]) == 1
    assert float(summary.loc[summary["business_line_count"] == 2, "pct_of_total"].iloc[0]) == 100.0
