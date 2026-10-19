"""Tests for commercial YTD display and growth helpers."""

from __future__ import annotations

import pandas as pd

from services.finance_customer_name_normalize import customer_name_lookup_key
from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    _aggregate_bdm_records,
    build_commercial_ytd_table_with_growth,
    commercial_ytd_totals_by_bdm,
    filter_valid_commercial_ytd,
    format_negative_income_transactions,
    is_valid_commercial_bdm,
)


def test_is_valid_commercial_bdm_excludes_renta_and_descartar() -> None:
    assert not is_valid_commercial_bdm("Renta")
    assert not is_valid_commercial_bdm("Descartar")
    assert is_valid_commercial_bdm("Mauricio Castro")
    assert not is_valid_commercial_bdm("")
    assert not is_valid_commercial_bdm("N/A")


def test_filter_valid_commercial_ytd_drops_excluded_names() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice", "N/A", "Renta", "Descartar"],
            "Jan 2026": [100.0, 50.0, 20.0, 10.0],
        }
    )
    filtered = filter_valid_commercial_ytd(ytd)
    assert list(filtered[COL_COMMERCIAL]) == ["Alice"]


def test_commercial_ytd_totals_by_bdm_sums_months() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice", "Bob"],
            "Jan 2026": [100.0, 50.0],
            "Feb 2026": [200.0, 25.0],
        }
    )
    totals = commercial_ytd_totals_by_bdm(ytd)
    assert totals["Alice"] == 300.0
    assert totals["Bob"] == 75.0


def test_build_commercial_ytd_table_with_growth() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice"],
            "Jan 2026": [100.0],
            "Feb 2026": [150.0],
            "Mar 2026": [120.0],
        }
    )
    table = build_commercial_ytd_table_with_growth(ytd)
    assert table.loc[0, "Feb 2026 Δ%"] == 50.0
    assert table.loc[0, "Avg Growth %"] == 50.0
    assert table.loc[0, "Mar 2026"] == 120.0
    assert "Mar 2026 Δ%" not in table.columns
    assert "Acum. Δ%" not in table.columns


def test_aggregate_bdm_records_positive_only_excludes_credits(monkeypatch) -> None:
    key = customer_name_lookup_key("Acme")
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.load_customer_bdm_lookup",
        lambda: {key: "Alice"},
    )
    register = pd.DataFrame(
        {
            "Name Customer": ["Acme", "Acme"],
            "Amount": [100.0, -40.0],
            "Date": ["2026-10-01", "2026-10-02"],
        }
    )
    net = _aggregate_bdm_records(register)
    positive = _aggregate_bdm_records(register, positive_only=True)
    assert len(net) == 1
    assert net[0]["amount"] == 60.0
    assert len(positive) == 1
    assert positive[0]["amount"] == 100.0


def test_format_negative_income_transactions_keeps_credits(monkeypatch) -> None:
    key = customer_name_lookup_key("coda production")
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.load_customer_bdm_lookup",
        lambda: {key: "CLAUDIA DURAN"},
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.load_customer_assigned_bdm_lookup",
        lambda: {key: "CLAUDIA DURAN"},
    )
    raw = pd.DataFrame(
        {
            "Date": ["2026-10-01", "2026-10-01"],
            "Transaction Type": ["Credit Memo", "Invoice"],
            "Num": ["517362", "999"],
            "Name": ["coda production", "coda production"],
            "Amount": [-75000.0, 150.0],
            "Business Line": ["Pending Review", "LTL"],
            "Entity": ["Blue Jay Trucking", "Blue Jay Trucking"],
            "Memo/Description": ["", ""],
        }
    )
    out = format_negative_income_transactions(raw)
    assert len(out) == 1
    assert out.loc[0, "Num"] == "517362"
    assert out.loc[0, "BDM"] == "CLAUDIA DURAN"
    assert out.loc[0, "Transaction Type"] == "Credit Memo"
    assert bool(out.loc[0, "highlightNegativeAmount"]) is True
