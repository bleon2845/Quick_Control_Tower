"""Tests for quickapp_quotes_analytics aggregation and Finances display helpers."""

from __future__ import annotations

import pandas as pd
from decimal import Decimal

from services.finance_bl_lines import BL_DRAYAGE
from services.finance_quickapp_quotes import BL_DISTRIBUTION, BL_LOCAL
from services.finance_quickapp_quotes_analytics import (
    aggregate_quickapp_quotes_rows,
    build_quotes_bl_status_card_metrics,
    filter_quickapp_quotes_analytics,
    quotes_analytics_total_invoice_value,
    quotes_analytics_total_quote_count,
)


def _row(
    *,
    row_id: int,
    service_line: str,
    service_type: str,
    payload: dict,
    year: int = 2026,
    month: int = 3,
) -> dict:
    return {
        "id": row_id,
        "service_line": service_line,
        "service_type": service_type,
        "year": year,
        "month": month,
        "row_payload": payload,
    }


def test_aggregate_counts_distinct_id_quote_by_status_and_bl() -> None:
    rows = [
        _row(
            row_id=1,
            service_line="INTERSTATE INLAND FREIGHT",
            service_type="DRAYAGE.",
            payload={
                "id_quote": "Q-1",
                "quotation_status": "WON",
                "quotation_total_invoice_value": "100",
                "quotation_total_payment_value": "80",
            },
        ),
        _row(
            row_id=2,
            service_line="INTERSTATE INLAND FREIGHT",
            service_type="DRAYAGE.",
            payload={
                "id_quote": "Q-1",
                "quotation_status": "WON",
                "quotation_total_invoice_value": "999",
                "quotation_total_payment_value": "999",
            },
        ),
        _row(
            row_id=3,
            service_line="INTERSTATE INLAND FREIGHT",
            service_type="DRAYAGE.",
            payload={
                "id_quote": "Q-2",
                "quotation_status": "PENDING",
                "quotation_total_invoice_value": "200",
                "quotation_total_payment_value": "150",
            },
        ),
    ]

    records = aggregate_quickapp_quotes_rows(rows)
    by_status = {(r["bl"], r["quotation_status"]): r for r in records}

    won = by_status[(BL_DRAYAGE, "WON")]
    assert won["quote_count"] == 1
    assert won["quotation_total_invoice_value"] == Decimal("100")
    assert won["quotation_total_payment_value"] == Decimal("80")

    pending = by_status[(BL_DRAYAGE, "PENDING")]
    assert pending["quote_count"] == 1
    assert pending["quotation_total_invoice_value"] == Decimal("200")


def test_aggregate_groups_by_bl() -> None:
    rows = [
        _row(
            row_id=1,
            service_line="FLORIDA LOCAL INLAND FREIGHT",
            service_type="DISTRIBUTION",
            payload={
                "id_quote": "Q-10",
                "quotation_status": "WON",
                "quotation_total_invoice_value": "50",
                "quotation_total_payment_value": "40",
            },
        ),
        _row(
            row_id=2,
            service_line="FLORIDA LOCAL INLAND FREIGHT",
            service_type="FTL",
            payload={
                "id_quote": "Q-11",
                "quotation_status": "WON",
                "quotation_total_invoice_value": "70",
                "quotation_total_payment_value": "60",
            },
        ),
    ]

    records = aggregate_quickapp_quotes_rows(rows)
    by_bl = {r["bl"]: r for r in records}

    assert by_bl[BL_DISTRIBUTION]["quote_count"] == 1
    assert by_bl[BL_LOCAL]["quote_count"] == 1
    assert by_bl[BL_DISTRIBUTION]["quotation_total_invoice_value"] == Decimal("50")
    assert by_bl[BL_LOCAL]["quotation_total_invoice_value"] == Decimal("70")


def test_aggregate_skips_rows_without_id_quote() -> None:
    rows = [
        _row(
            row_id=1,
            service_line="INTERSTATE INLAND FREIGHT",
            service_type="DRAYAGE.",
            payload={"quotation_status": "WON"},
        ),
    ]
    assert aggregate_quickapp_quotes_rows(rows) == []


def test_filter_and_card_metrics_for_finances_display() -> None:
    frame = pd.DataFrame(
        [
            {
                "year": 2026,
                "month": 6,
                "bl": BL_DRAYAGE,
                "quotation_status": "WON",
                "quote_count": 3,
                "quotation_total_invoice_value": 300.0,
                "quotation_total_payment_value": 200.0,
            },
            {
                "year": 2026,
                "month": 6,
                "bl": BL_DRAYAGE,
                "quotation_status": "PENDING",
                "quote_count": 2,
                "quotation_total_invoice_value": 150.0,
                "quotation_total_payment_value": 100.0,
            },
            {
                "year": 2026,
                "month": 5,
                "bl": BL_LOCAL,
                "quotation_status": "WON",
                "quote_count": 1,
                "quotation_total_invoice_value": 50.0,
                "quotation_total_payment_value": 40.0,
            },
        ]
    )

    filtered = filter_quickapp_quotes_analytics(
        frame,
        business_line=BL_DRAYAGE,
        year=2026,
        month=6,
        status="All",
    )
    assert len(filtered) == 2
    assert quotes_analytics_total_quote_count(filtered) == 5
    assert quotes_analytics_total_invoice_value(filtered) == 450.0

    cards = build_quotes_bl_status_card_metrics(filtered)
    assert len(cards) == 2
    assert int(cards.loc[cards["quotation_status"] == "WON", "quote_count"].iloc[0]) == 3
