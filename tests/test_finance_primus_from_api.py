"""Tests mapper Primus API → columnas Finances."""

from __future__ import annotations

from services.finance_primus_from_api import (
    analytics_row_to_finance_record,
    normalize_finance_mode,
)
from services.finance_primus_parser import (
    COL_BILLTO_AMOUNT,
    COL_CURRENT_STATUS,
    COL_MODE,
    MODE_FULL_TRUCKLOAD,
    MODE_LTL,
    summarize_primus_for_income_matrix,
    summarize_primus_ftl_for_income_matrix,
)
import pandas as pd


def test_normalize_finance_mode_ftl_aliases() -> None:
    assert normalize_finance_mode("LTL") == MODE_LTL
    assert normalize_finance_mode("FTL") == MODE_FULL_TRUCKLOAD
    assert normalize_finance_mode("FULL TRUCKLOAD") == MODE_FULL_TRUCKLOAD


def test_analytics_row_maps_required_finance_columns() -> None:
    row = analytics_row_to_finance_record(
        {
            "bol_number": "BL-9",
            "shipment_mode": "FTL",
            "track_last_status_internal": "READY TO INVOICE",
            "bill_to_amount": 120.5,
            "invoice_amount": 120.5,
            "customer_quote_amount": 100.0,
            "third_party_name": "Acme",
            "user_name": "rep1",
        },
        year=2026,
        month=8,
    )
    assert row["BOL#"] == "BL-9"
    assert row[COL_MODE] == MODE_FULL_TRUCKLOAD
    assert row[COL_CURRENT_STATUS] == "READY TO INVOICE"
    assert row[COL_BILLTO_AMOUNT] == 120.5
    assert row["_source"] == "api"
    assert row["_book_year"] == 2026
    assert row["_book_month"] == 8


def test_mapped_rows_feed_existing_finance_rules() -> None:
    df = pd.DataFrame(
        [
            analytics_row_to_finance_record(
                {
                    "bol_number": "A",
                    "shipment_mode": "LTL",
                    "track_last_status_internal": "READY TO INVOICE",
                    "bill_to_amount": 100,
                },
                year=2026,
                month=8,
            ),
            analytics_row_to_finance_record(
                {
                    "bol_number": "B",
                    "shipment_mode": "LTL",
                    "track_last_status_internal": "IN TRANSIT",
                    "bill_to_amount": 40,
                },
                year=2026,
                month=8,
            ),
            analytics_row_to_finance_record(
                {
                    "bol_number": "C",
                    "shipment_mode": "FTL",
                    "track_last_status_internal": "READY TO INVOICE",
                    "bill_to_amount": 200,
                },
                year=2026,
                month=8,
            ),
            analytics_row_to_finance_record(
                {
                    "bol_number": "D",
                    "shipment_mode": "LTL",
                    "track_last_status_internal": "INVOICED",
                    "bill_to_amount": 999,
                },
                year=2026,
                month=8,
            ),
        ]
    )
    ltl_aprobado, ltl_ejec = summarize_primus_for_income_matrix(df)
    ftl_aprobado, ftl_ejec = summarize_primus_ftl_for_income_matrix(df)
    assert ltl_aprobado == 100.0
    assert ltl_ejec == 40.0
    assert ftl_aprobado == 200.0
    assert ftl_ejec == 0.0
