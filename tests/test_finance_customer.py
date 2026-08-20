"""Tests for Name Customer extraction and customer file validation."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_business_line import extract_name_customer
from services.finance_customer_name_normalize import customer_name_lookup_key
from services.finance_customer_quickbooks import (
    upsert_customer_rows,
    validate_customer_df,
)


def test_extract_name_customer_before_colon() -> None:
    assert extract_name_customer("ACME Corp: 501010 Project") == "ACME Corp"


def test_extract_name_customer_collapses_spaces_and_aliases() -> None:
    assert extract_name_customer("LT  INTERNATIONAL: WH") == "LT INTERNATIONAL"
    assert extract_name_customer("TAGGART INTERNATIONAL LTD") == (
        "TAGGART INTERNATIONAL,LTD"
    )
    assert (
        extract_name_customer("GRUPO LOGISTICO CARGO TRADING DE\u00a0 COLOMBIA S.A.S.")
        == "GRUPO LOGISTICO CARGO TRADING DE COLOMBIA S.A.S."
    )


def test_validate_customer_df_rejects_duplicates() -> None:
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Same Client", "Same Client"],
            "BDM": ["A", "B"],
            "ASSIGNED BDM": ["A", "B"],
        }
    )
    ok, errors = validate_customer_df(df)
    assert not ok
    assert any("Duplicate" in msg for msg in errors)


def test_validate_customer_df_rejects_normalized_name_duplicates() -> None:
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": [
                "TAGGART INTERNATIONAL,LTD",
                "TAGGART INTERNATIONAL LTD",
                "BeNat",
                "BENAT",
            ],
            "BDM": ["A", "A", "B", "B"],
            "ASSIGNED BDM": ["A", "A", "B", "B"],
        }
    )
    ok, errors = validate_customer_df(df)
    assert not ok
    assert sum("Duplicate" in msg for msg in errors) == 2


def test_validate_customer_df_rejects_existing_catalog_customers() -> None:
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": [
                "Brand New LLC",
                "LT INTERNATIONAL",
                "taggart international ltd",
            ],
            "BDM": ["A", "A", "A"],
            "ASSIGNED BDM": ["A", "A", "A"],
        }
    )
    lookup = {
        customer_name_lookup_key("LT INTERNATIONAL"): "LT INTERNATIONAL",
        customer_name_lookup_key("TAGGART INTERNATIONAL,LTD"): (
            "TAGGART INTERNATIONAL,LTD"
        ),
    }
    ok, errors = validate_customer_df(df, existing_lookup=lookup)
    assert not ok
    assert any("Customer 'LT INTERNATIONAL' already exists." in msg for msg in errors)
    assert any(
        "already exists as 'TAGGART INTERNATIONAL,LTD'" in msg for msg in errors
    )
    assert not any("Brand New LLC" in msg for msg in errors)


def test_upsert_customer_rows_rejects_existing_catalog_customers(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.ensure_customer_quickbooks_schema",
        lambda eng=None: None,
    )
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.load_customer_name_spelling_lookup",
        lambda eng=None: {customer_name_lookup_key("Acme"): "Acme"},
    )
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Acme"],
            "BDM": ["CORPORATIVO"],
            "ASSIGNED BDM": ["Juan Rojas"],
        }
    )
    with pytest.raises(ValueError, match="already exists"):
        upsert_customer_rows(df)
