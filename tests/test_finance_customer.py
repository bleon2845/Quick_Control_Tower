"""Tests for Name Customer extraction and customer file validation."""

from __future__ import annotations

import pandas as pd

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
    assert extract_name_customer("BIONATUR PLASTIC BAGS:501010001330") == (
        "BIONATUR PLASTIC BAGS LLC"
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


def test_validate_customer_df_allows_existing_catalog_customers() -> None:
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
    assert ok
    assert errors == []


class _FakeResult:
    rowcount = 1


class _FakeConn:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, sql, params=None):
        del params
        self.statements.append(str(sql))
        return _FakeResult()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeDb:
    def __init__(self) -> None:
        self.conn = _FakeConn()

    def begin(self):
        return self.conn


def test_upsert_customer_rows_updates_existing_catalog_customers(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.ensure_customer_quickbooks_schema",
        lambda eng=None, seed_assigned_bdm=True: None,
    )
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.load_customer_name_spelling_lookup",
        lambda eng=None: {customer_name_lookup_key("Acme"): "Acme"},
    )
    db = _FakeDb()
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Acme"],
            "BDM": ["CORPORATIVO"],
            "ASSIGNED BDM": ["Juan Rojas"],
            "CUSTOMER PROFILE": ["Shipper"],
            "INDUSTRY": ["Retail"],
            "ORIGIN COUNTRY": ["USA"],
            "CUSTOMER LANGUAGE": ["English"],
            "REGION": ["Southeast"],
        }
    )
    updated = upsert_customer_rows(df, eng=db, actor="finance@quick.com")
    assert updated == 1
    sql = " ".join(db.conn.statements)
    assert "UPDATE customer_quickbooks" in sql
    assert "INSERT INTO customer_quickbooks" not in sql


def test_upsert_customer_rows_inserts_new_catalog_customers(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.ensure_customer_quickbooks_schema",
        lambda eng=None, seed_assigned_bdm=True: None,
    )
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.load_customer_name_spelling_lookup",
        lambda eng=None: {},
    )
    db = _FakeDb()
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Brand New LLC"],
            "BDM": ["CORPORATIVO"],
            "ASSIGNED BDM": ["Juan Rojas"],
        }
    )
    inserted = upsert_customer_rows(df, eng=db, actor="finance@quick.com")
    assert inserted == 1
    sql = " ".join(db.conn.statements)
    assert "INSERT INTO customer_quickbooks" in sql
