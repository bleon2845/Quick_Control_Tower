"""Tests for QuickBooks register file header aliases."""

from __future__ import annotations

import io

import pandas as pd

from services.finance_register_parser import find_header_row_and_columns, parse_finance_register


def _build_register_csv(*, account_header: str) -> bytes:
    rows = [
        ["", "", "", "", "", "", "", "", ""],
        [
            "Transaction date",
            "Transaction Type",
            "Num",
            "Name",
            "Description",
            account_header,
            "Item split account",
            "Amount",
            "Balance",
        ],
        ["", "", "", "", "", "", "", "", ""],
        ["01/15/2026", "Invoice", "1001", "Acme", "Freight", "501010", "Income", "1,250.00", "1,250.00"],
    ]
    buffer = io.StringIO()
    pd.DataFrame(rows).to_csv(buffer, index=False, header=False)
    return buffer.getvalue().encode("utf-8")


def test_find_header_row_accepts_account_name_alias() -> None:
    raw = pd.read_csv(io.BytesIO(_build_register_csv(account_header="Account Name")), header=None)
    header_row, columns = find_header_row_and_columns(raw)
    assert header_row == 1
    assert columns["Account"] == 5
    assert columns["Date"] == 0
    assert columns["Memo/Description"] == 4
    assert columns["Split"] == 6


def test_parse_finance_register_with_account_name_alias() -> None:
    result = parse_finance_register(
        _build_register_csv(account_header="Account Name"),
        filename="blue_jay.csv",
    )
    assert len(result.dataframe) == 1
    assert result.dataframe.iloc[0]["Account"] == "501010"
    assert result.dataframe.iloc[0]["Amount"] == 1250.0
