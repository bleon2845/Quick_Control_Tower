"""Tests for new customer by BDM logic."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_newcustomer_by_bdm import (
    build_newcustomer_by_bdm_records,
    build_newcustomer_detail_for_display,
    compute_new_customer_metrics_for_period,
    missing_newcustomer_records,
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
    assert feb[0]["bdm"] == "ALICE"
    assert feb[0]["amount"] == 50.0

    mar = compute_new_customer_metrics_for_period(df, year=2026, month=3)
    assert len(mar) == 1
    assert mar[0]["name_customer"] == "C"
    assert mar[0]["bdm"] == "BOB"
    assert mar[0]["amount"] == 80.0


def test_missing_newcustomer_records_adds_only_absent_keys() -> None:
    computed = build_newcustomer_by_bdm_records(_customer_df())
    existing = pd.DataFrame(
        [
            {
                "name_customer": "B",
                "bdm": "ALICE",
                "year": 2026,
                "month": 2,
                "amount": 50.0,
            }
        ]
    )
    missing = missing_newcustomer_records(computed, existing)
    assert len(missing) == 1
    assert missing[0]["name_customer"] == "C"
    assert missing[0]["bdm"] == "BOB"


def test_missing_newcustomer_records_returns_all_when_empty_existing() -> None:
    computed = build_newcustomer_by_bdm_records(_customer_df())
    missing = missing_newcustomer_records(computed, pd.DataFrame())
    assert len(missing) == len(computed)


def test_newcustomer_detail_display_works_without_assigned_bdm(monkeypatch) -> None:
    long_df = pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "year": 2026,
                "month": 3,
                "amount": 80.0,
            }
        ]
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.load_newcustomer_by_bdm_long",
        lambda *, eng=None: long_df,
    )
    detail = build_newcustomer_detail_for_display(2026, 3)
    assert "ASSIGNED BDM" in detail.columns
    assert detail.iloc[0]["Name Customer"] == "Acme"