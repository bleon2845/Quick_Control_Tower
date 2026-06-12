"""Tests for Drayage / FTL quotes parsers."""

from __future__ import annotations

import io

import pandas as pd

from services.finance_bl_lines import BL_DRAYAGE, BL_FTL
from services.finance_quotes_parser import (
    parse_drayage_quotes_file,
    parse_ftl_quotes_file,
)


def _drayage_csv() -> bytes:
    frame = pd.DataFrame(
        [
            {
                "Month": "March 2026",
                "Date": "2026-03-05",
                "Email Subject": "Quote request",
                "Customer": "Acme Corp",
                "BDM": "Alice",
                "Origin": "LA",
                "Destination": "NY",
                "Rate": 1500,
                "Cost": 1000,
                "Profit": 500,
                "% Profit": "33%",
                "Status": "Won",
                "Reason": "",
                "Comments": "OK",
            }
        ]
    )
    return frame.to_csv(index=False).encode("utf-8")


def _ftl_csv() -> bytes:
    frame = pd.DataFrame(
        [
            {
                "Month": "March",
                "Date": "2026-03-10",
                "Quote or ID": "Q-100",
                "Email Subject": "FTL quote",
                "BDM": "Bob",
                "Origin": "Dallas",
                "Destination": "Houston",
                "type of vehicle": "Dry Van",
                "Customer": "Beta LLC",
                "Cost": 800,
                "Rate": 1200,
                "Profit": 400,
                "% Profit": 33.33,
                "Status": "Pending",
                "Reason": "",
                "Comments": "",
            }
        ]
    )
    return frame.to_csv(index=False).encode("utf-8")


def test_parse_drayage_quotes_file() -> None:
    result = parse_drayage_quotes_file(_drayage_csv(), filename="drayage.csv")
    assert result.business_line == BL_DRAYAGE
    assert len(result.dataframe) == 1
    row = result.dataframe.iloc[0]
    assert int(row["_parsed_year"]) == 2026
    assert int(row["_parsed_month"]) == 3
    assert row["Customer"] == "Acme Corp"


def test_parse_ftl_quotes_file() -> None:
    result = parse_ftl_quotes_file(_ftl_csv(), filename="ftl.csv")
    assert result.business_line == BL_FTL
    assert len(result.dataframe) == 1
    row = result.dataframe.iloc[0]
    assert row["Quote or ID"] == "Q-100"
    assert row["type of vehicle"] == "Dry Van"
    assert int(row["_parsed_year"]) == 2026
    assert int(row["_parsed_month"]) == 3


def test_parse_drayage_missing_columns_raises() -> None:
    frame = pd.DataFrame([{"Month": "March", "Date": "2026-03-01"}])
    payload = frame.to_csv(index=False).encode("utf-8")
    try:
        parse_drayage_quotes_file(payload, filename="bad.csv")
        raised = False
    except ValueError as error:
        raised = True
        assert "Missing required columns" in str(error)
    assert raised


def test_parse_drayage_handles_blank_month_and_date_without_crashing() -> None:
    frame = pd.DataFrame(
        [
            {
                "Month": None,
                "Date": None,
                "Email Subject": "Quote request",
                "Customer": "Acme Corp",
                "BDM": "Alice",
                "Origin": "LA",
                "Destination": "NY",
                "Rate": 1500,
                "Cost": 1000,
                "Profit": 500,
                "% Profit": "33%",
                "Status": "Pending",
                "Reason": "",
                "Comments": "",
            }
        ]
    )
    payload = frame.to_csv(index=False).encode("utf-8")
    result = parse_drayage_quotes_file(payload, filename="drayage.csv")
    assert len(result.dataframe) == 1
    row = result.dataframe.iloc[0]
    assert pd.isna(row["_parsed_year"]) or row["_parsed_year"] is None
    assert pd.isna(row["_parsed_month"]) or row["_parsed_month"] is None


def test_build_drayage_quotes_template_csv_has_required_columns() -> None:
    from services.finance_quotes_parser import build_drayage_quotes_template_csv

    payload = build_drayage_quotes_template_csv().decode("utf-8-sig")
    frame = pd.read_csv(io.BytesIO(payload.encode("utf-8")))
    assert list(frame.columns) == list(DRAYAGE_QUOTES_COLUMNS)


def test_normalize_status_maps_lost_variants() -> None:
    from services.finance_quotes_parser import _normalize_status

    assert _normalize_status("Lost") == "Lost"
    assert _normalize_status("LOST") == "Lost"
    assert _normalize_status("Declined") == "Lost"
    assert _normalize_status("Cancelled") == "Lost"
    assert _normalize_status("Won") == "Won"
    assert _normalize_status("Pending") == "Pending"
