"""Tests for ASSIGNED BDM catalog, customer file, and customers table."""

from __future__ import annotations

import pandas as pd

from services.finance_assigned_bdm_catalog import (
    parse_assigned_bdm_assignments,
)
from services.finance_customer_quickbooks import (
    CUSTOMER_COLUMNS,
    build_customer_template_csv,
    normalize_customer_df,
    parse_customer_file,
    validate_customer_df,
)
from services.finance_customer_summary import build_customer_summary_pivot_df
from services.finance_business_line import BUSINESS_LINE_TRANSFER


def test_assigned_bdm_catalog_parses_official_list() -> None:
    rows = parse_assigned_bdm_assignments()
    by_name = {name.casefold(): bdm for name, bdm in rows}
    assert len(rows) >= 400
    assert by_name["mbr industries"] == "MAURICIO CASTRO"
    assert by_name["cordialsa usa, inc"] == "CLAUDIA DURAN"
    assert by_name["ao & aoc freight corporation"] == "VANESSA HERNANDEZ"
    assert by_name["zenith express"] == "VANESSA HERNANDEZ"
    assert by_name["lt international"] == "JUAN ROJAS"


def test_customer_template_includes_assigned_bdm() -> None:
    csv = build_customer_template_csv().decode("utf-8-sig")
    header = csv.splitlines()[0]
    assert header == ",".join(CUSTOMER_COLUMNS)


def test_parse_customer_file_accepts_bdm_assigned_alias() -> None:
    raw = (
        "NAME CUSTOMER,BDM,BDM ASSIGNED\n"
        "Acme LLC,CORPORATIVO,Mauricio Castro\n"
    ).encode("utf-8")
    parsed = parse_customer_file(raw, filename="customers.csv")
    assert list(parsed.columns) == list(CUSTOMER_COLUMNS)
    assert parsed.iloc[0]["ASSIGNED BDM"] == "Mauricio Castro"
    assert parsed.iloc[0]["CUSTOMER PROFILE"] == ""
    assert "CUSTOMER PROFILE" not in parsed.attrs["customer_file_columns"]


def test_parse_customer_file_reads_profile_columns() -> None:
    raw = (
        "NAME CUSTOMER,BDM,ASSIGNED BDM,CUSTOMER PROFILE,INDUSTRY,"
        "ORIGIN COUNTRY,CUSTOMER LANGUAGE,REGION\n"
        "Acme LLC,CORPORATIVO,Mauricio Castro,Shipper,Retail,USA,English,Southeast\n"
    ).encode("utf-8")
    parsed = parse_customer_file(raw, filename="customers.csv")
    assert parsed.iloc[0]["CUSTOMER PROFILE"] == "Shipper"
    assert parsed.iloc[0]["REGION"] == "Southeast"


def test_validate_customer_df_requires_assigned_bdm() -> None:
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Acme"],
            "BDM": ["CORPORATIVO"],
            "ASSIGNED BDM": [""],
        }
    )
    ok, errors = validate_customer_df(df)
    assert not ok
    assert any("ASSIGNED BDM is required" in msg for msg in errors)


def test_normalize_customer_df_keeps_both_commercial_columns() -> None:
    df = pd.DataFrame(
        {
            "NAME CUSTOMER": ["Acme"],
            "BDM": ["CORPORATIVO"],
            "ASSIGNED BDM": ["Jua Rojas"],
        }
    )
    normalized = normalize_customer_df(df)
    assert normalized.iloc[0]["bdm"] == "CORPORATIVO"
    assert normalized.iloc[0]["assigned_bdm"] == "JUAN ROJAS"


def test_customers_summary_includes_assigned_bdm_column(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.finance_customer_quickbooks.load_customer_assigned_bdm_lookup",
        lambda eng=None: {},
    )
    source = pd.DataFrame(
        [
            {
                "name_customer": "Acme",
                "bdm": "CORPORATIVO",
                "assigned_bdm": "MAURICIO CASTRO",
                "business_line": BUSINESS_LINE_TRANSFER,
                "year": 2026,
                "month": 6,
                "amount": 1000.0,
            }
        ]
    )
    pivot = build_customer_summary_pivot_df(source)
    assert list(pivot.columns[:4]) == [
        "Name Customer",
        "BDM",
        "ASSIGNED BDM",
        "Business Line",
    ]
    assert pivot.iloc[0]["ASSIGNED BDM"] == "MAURICIO CASTRO"


def test_fill_missing_assigned_bdm_uses_catalog_lookup(monkeypatch) -> None:
    from services.finance_customer_name_normalize import customer_name_lookup_key
    from services.finance_customer_quickbooks import fill_missing_assigned_bdm

    monkeypatch.setattr(
        "services.finance_customer_quickbooks.load_customer_assigned_bdm_lookup",
        lambda eng=None: {customer_name_lookup_key("Acme"): "JUAN ROJAS"},
    )
    df = pd.DataFrame(
        [
            {"name_customer": "Acme", "assigned_bdm": ""},
            {"name_customer": "Acme", "assigned_bdm": "MAURICIO CASTRO"},
            {"name_customer": "Beta", "assigned_bdm": "CLAUDIA DURAN"},
        ]
    )
    filled = fill_missing_assigned_bdm(df)
    assert filled.iloc[0]["assigned_bdm"] == "JUAN ROJAS"
    assert filled.iloc[1]["assigned_bdm"] == "JUAN ROJAS"
    assert filled.iloc[2]["assigned_bdm"] == "CLAUDIA DURAN"
