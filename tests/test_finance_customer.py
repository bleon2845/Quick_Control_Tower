"""Tests for Name Customer extraction and customer file validation."""

from __future__ import annotations

import pandas as pd

from services.finance_business_line import extract_name_customer
from services.finance_customer_quickbooks import validate_customer_df


def test_extract_name_customer_before_colon() -> None:
    assert extract_name_customer("ACME Corp: 501010 Project") == "ACME Corp"


def test_extract_name_customer_without_colon() -> None:
    assert extract_name_customer("Simple Name") == "Simple Name"


def test_validate_customer_df_rejects_duplicates() -> None:
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Same Client", "Same Client"],
            "BDM": ["A", "B"],
        }
    )
    ok, errors = validate_customer_df(df)
    assert not ok
    assert any("Duplicate" in msg for msg in errors)
