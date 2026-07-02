"""Inbound ASN KPI: cantidades sin PO y clave de orden ASN fallback."""

from __future__ import annotations

import pandas as pd

from services import asn_analysis


def _sample_row(
    *,
    asn_id: int,
    po: str | None,
    booked: str,
    expected: float,
    booked_qty: float,
    on_time: str = "ON TIME",
) -> dict:
    return {
        "ID": asn_id,
        "POREFERENCE": po,
        "BOOKEDINDATE": booked,
        "QUANTITYEXPECTED": expected,
        "QUANTITYBOOKED": booked_qty,
        "QUANTITYEXPECTEDLEFT": 0,
        "ON_TIME": on_time,
        "TYPE": "NORMAL",
        "SKU": "SKU-1",
    }


def test_summary_quantities_include_rows_without_po_reference() -> None:
    df = pd.DataFrame(
        [
            _sample_row(asn_id=1, po="PO-100", booked="2026-05-15", expected=100, booked_qty=100),
            _sample_row(asn_id=1636, po=None, booked="2026-06-17", expected=4168, booked_qty=4168),
        ]
    )
    june = df[pd.to_datetime(df["BOOKEDINDATE"]).dt.month == 6]
    summary = asn_analysis.calculate_poreference_on_time_summary(june)

    assert summary["quantity_expected"] == 4168
    assert summary["quantity_received"] == 4168
    assert summary["total_orders"] == 1


def test_summary_card_matches_historical_chart_for_june() -> None:
    df = pd.DataFrame(
        [
            _sample_row(asn_id=1, po="PO-100", booked="2026-05-28", expected=100, booked_qty=100),
            _sample_row(asn_id=1636, po=None, booked="2026-06-17", expected=4168, booked_qty=4168),
        ]
    )
    june = df[pd.to_datetime(df["BOOKEDINDATE"]).dt.month == 6]
    summary = asn_analysis.calculate_poreference_on_time_summary(june)
    chart = asn_analysis.calculate_expected_vs_received_by_period(
        df,
        date_column="BOOKEDINDATE",
        period="month",
    )
    june_period = chart[chart["PERIOD"] == "2026-06"].iloc[0]

    assert summary["quantity_expected"] == june_period["QUANTITY_EXPECTED"]
    assert summary["quantity_received"] == june_period["QUANTITY_RECEIVED"]


def test_asn_count_uses_id_not_po_reference() -> None:
    df = pd.DataFrame(
        [
            _sample_row(asn_id=1636, po=None, booked="2026-06-17", expected=100, booked_qty=100),
            _sample_row(asn_id=1636, po=None, booked="2026-06-17", expected=200, booked_qty=200),
            _sample_row(asn_id=1637, po=None, booked="2026-06-18", expected=50, booked_qty=50),
        ]
    )
    summary = asn_analysis.calculate_poreference_on_time_summary(df)
    assert summary["total_orders"] == 2
    assert summary["quantity_expected"] == 350


def test_orders_on_time_by_period_uses_asn_id() -> None:
    df = pd.DataFrame(
        [
            _sample_row(asn_id=1636, po=None, booked="2026-06-17", expected=10, booked_qty=10),
        ]
    )
    chart = asn_analysis.calculate_orders_on_time_by_period(
        df,
        date_column="BOOKEDINDATE",
        period="month",
    )
    assert not chart.empty
    assert int(chart.iloc[0]["TOTAL_ORDERS"]) == 1
