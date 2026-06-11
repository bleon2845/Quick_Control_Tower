"""Tests for manual new-customer-by-BDM upload."""

from __future__ import annotations

import pandas as pd

from services.finance_quickbooks_newcustomer_by_bdm import (
    normalize_newcustomer_by_bdm_upload_df,
    validate_newcustomer_by_bdm_upload_df,
)


def test_validate_newcustomer_by_bdm_upload_df_accepts_valid_row() -> None:
    df = pd.DataFrame(
        [
            {
                "NAME CUSTOMER": "Alpha Corp",
                "BDM": "Alice",
                "YEAR": 2026,
                "MONTH": 6,
                "AMOUNT": 1500.0,
            }
        ]
    )
    ok, errors = validate_newcustomer_by_bdm_upload_df(df)
    assert ok is True
    assert errors == []


def test_validate_newcustomer_by_bdm_upload_df_accepts_excluded_chart_bdms() -> None:
    df = pd.DataFrame(
        [
            {
                "NAME CUSTOMER": "Alpha Corp",
                "BDM": "Renta",
                "YEAR": 2026,
                "MONTH": 6,
                "AMOUNT": 1500.0,
            },
            {
                "NAME CUSTOMER": "Beta Corp",
                "BDM": "Descartar",
                "YEAR": 2026,
                "MONTH": 6,
                "AMOUNT": 800.0,
            },
        ]
    )
    ok, errors = validate_newcustomer_by_bdm_upload_df(df)
    assert ok is True
    assert errors == []


def test_normalize_newcustomer_by_bdm_upload_df_maps_columns() -> None:
    df = pd.DataFrame(
        [
            {
                "NAME CUSTOMER": "Alpha Corp",
                "BDM": "Alice",
                "YEAR": 2026,
                "MONTH": "June",
                "AMOUNT": "1,500",
            }
        ]
    )
    ok, _ = validate_newcustomer_by_bdm_upload_df(df)
    assert ok is True
    normalized = normalize_newcustomer_by_bdm_upload_df(df)
    assert normalized.iloc[0]["name_customer"] == "Alpha Corp"
    assert normalized.iloc[0]["month"] == 6
    assert normalized.iloc[0]["amount"] == 1500.0
