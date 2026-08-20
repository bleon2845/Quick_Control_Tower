"""Tests for customer name normalization."""

from __future__ import annotations

import pandas as pd

from services.finance_customer_name_normalize import (
    build_customer_name_canonical_map,
    normalize_commercial_bdm_name,
    normalize_customer_names_in_df,
    normalize_newcustomer_records_df,
)


def test_similar_names_resolve_to_longest() -> None:
    canonical = build_customer_name_canonical_map(["JUA ROJAS", "JUAN ROJAS"])
    assert canonical["JUA ROJAS"] == "JUAN ROJAS"
    assert canonical["JUAN ROJAS"] == "JUAN ROJAS"


def test_normalize_customer_names_merges_amounts() -> None:
    df = pd.DataFrame(
        [
            {
                "name_customer": "JUA ROJAS",
                "bdm": "Alice",
                "year": 2026,
                "month": 2,
                "amount": 100.0,
            },
            {
                "name_customer": "JUAN ROJAS",
                "bdm": "Alice",
                "year": 2026,
                "month": 2,
                "amount": 50.0,
            },
        ]
    )
    normalized = normalize_customer_names_in_df(df)
    assert len(normalized) == 1
    assert normalized.iloc[0]["name_customer"] == "JUAN ROJAS"
    assert normalized.iloc[0]["amount"] == 150.0


def test_normalize_commercial_bdm_alias() -> None:
    assert normalize_commercial_bdm_name("Jua Rojas") == "JUAN ROJAS"
    assert normalize_commercial_bdm_name("JUAN ROJAS") == "JUAN ROJAS"


def test_consolidate_preserves_new_customers_count_column() -> None:
    df = pd.DataFrame(
        [
            {
                "bdm": "JUA ROJAS",
                "year": 2026,
                "month": 4,
                "new_customers_count": 1,
                "amount": 750.0,
            },
            {
                "bdm": "JUAN ROJAS",
                "year": 2026,
                "month": 4,
                "new_customers_count": 1,
                "amount": 707.0,
            },
        ]
    )
    normalized = normalize_newcustomer_records_df(df)
    assert "new_customers_count" in normalized.columns
    assert "amount" in normalized.columns


def test_normalize_newcustomer_keeps_mixed_case_and_merges_aliases() -> None:
    df = pd.DataFrame(
        [
            {
                "name_customer": "BeNat",
                "bdm": "JUAN ROJAS",
                "year": 2026,
                "month": 7,
                "amount": 10.0,
            },
            {
                "name_customer": "BENAT",
                "bdm": "JUAN ROJAS",
                "year": 2026,
                "month": 7,
                "amount": 5.0,
            },
            {
                "name_customer": "TAGGART INTERNATIONAL LTD",
                "bdm": "MAURICIO CASTRO",
                "year": 2026,
                "month": 4,
                "amount": 54.0,
            },
        ]
    )
    normalized = normalize_newcustomer_records_df(df)
    by_name = {
        str(row["name_customer"]): float(row["amount"])
        for _, row in normalized.iterrows()
    }
    assert by_name["BeNat"] == 15.0
    assert by_name["TAGGART INTERNATIONAL,LTD"] == 54.0


def test_normalize_newcustomer_preserves_assigned_bdm() -> None:
    df = pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "assigned_bdm": "Juan Rojas",
                "year": 2026,
                "month": 7,
                "amount": 10.0,
            },
            {
                "name_customer": "Acme",
                "bdm": "Alice",
                "assigned_bdm": "Juan Rojas",
                "year": 2026,
                "month": 7,
                "amount": 5.0,
            },
        ]
    )
    normalized = normalize_newcustomer_records_df(df)
    assert list(normalized.columns).count("assigned_bdm") == 1
    assert "assigned_bdm" in normalized.columns
    assert len(normalized) == 1
    assert float(normalized.iloc[0]["amount"]) == 15.0
    assert str(normalized.iloc[0]["assigned_bdm"]).strip() == "Juan Rojas"


def test_normalize_newcustomer_records_merges_bdm_variants() -> None:
    df = pd.DataFrame(
        [
            {
                "bdm": "JUA ROJAS",
                "year": 2026,
                "month": 4,
                "new_customers_count": 1,
                "amount": 750.0,
            },
            {
                "bdm": "JUAN ROJAS",
                "year": 2026,
                "month": 4,
                "new_customers_count": 1,
                "amount": 707.0,
            },
        ]
    )
    normalized = normalize_newcustomer_records_df(df)
    assert len(normalized) == 1
    assert normalized.iloc[0]["bdm"] == "JUAN ROJAS"
    assert normalized.iloc[0]["new_customers_count"] == 2
    assert normalized.iloc[0]["amount"] == 1457.0
