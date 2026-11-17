"""Tests unitarios de agregaciones Brokerage."""

import pandas as pd

from services.brokerage_analysis import (
    build_booking_rows,
    build_summary,
    prepare_brokerage_frame,
)
from services.etl.primus_shipments_analytics_transform import (
    ETAPA_EN_TRANSITO,
    ETAPA_PENDIENTE_BOOKING,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "bol_id": 1,
                "bol_number": "1",
                "user_name": "ana",
                "linea": "LTL",
                "etapa": ETAPA_PENDIENTE_BOOKING,
                "third_party_name": "Client A",
                "lane": "FL - TX",
                "bill_to_amount": 100.0,
                "cost_amount": 80.0,
                "cost_source": "Booking Real",
                "track_book_date": "2026-07-10",
                "pickup_date_estimated": "2026-07-11",
                "delivery_date_estimated": "2026-07-15",
                "track_last_status_internal": "SHIPMENT CREATED",
                "vendor_name": "Carrier",
            },
            {
                "bol_id": 2,
                "bol_number": "2",
                "user_name": "ana",
                "linea": "FTL",
                "etapa": ETAPA_EN_TRANSITO,
                "third_party_name": "Client B",
                "lane": "NJ - FL",
                "bill_to_amount": 500.0,
                "cost_amount": 400.0,
                "cost_source": "Estimado",
                "track_book_date": "2026-07-20",
                "pickup_date_estimated": "2026-07-21",
                "delivery_date_estimated": "2026-07-25",
                "track_last_status_internal": "SHIPMENT IS IN TRANSIT",
                "vendor_name": "Carrier 2",
            },
        ]
    )


def test_prepare_and_summary() -> None:
    prepared = prepare_brokerage_frame(_sample_df())
    assert len(prepared) == 2
    summary = build_summary(prepared, mode="ALL", comercial="ALL")
    assert summary["facturado"] == 600.0
    assert summary["pendientesBooking"] == 1
    assert summary["enTransito"] == 1
    assert summary["clientesActivos"] == 2
    pend = next(f for f in summary["funnel"] if "Pending" in f["etapa"] or "Pendiente" in f["etapa"])
    assert pend["count"] == 1
    assert pend["pct"] == 0.5
    assert "newSinceSync" in pend


def test_summary_date_filter() -> None:
    summary = build_summary(
        _sample_df(),
        mode="ALL",
        comercial="ALL",
        date_from="2026-07-15",
        date_to="2026-07-31",
    )
    assert summary["facturado"] == 500.0
    assert summary["pendientesBooking"] == 0
    assert summary["enTransito"] == 1


def test_summary_year_monthly_average() -> None:
    """Monthly average uses year scope (total / months with data in year)."""
    df = pd.DataFrame(
        [
            {
                "bol_id": 1,
                "bol_number": "1",
                "user_name": "ana",
                "linea": "LTL",
                "etapa": ETAPA_EN_TRANSITO,
                "third_party_name": "Client A",
                "lane": "FL - TX",
                "bill_to_amount": 100.0,
                "cost_amount": 80.0,
                "cost_source": "Booking Real",
                "track_book_date": "2026-07-10",
                "pickup_date_estimated": "2026-07-11",
                "delivery_date_estimated": "2026-07-15",
                "track_last_status_internal": "SHIPMENT IS IN TRANSIT",
                "vendor_name": "Carrier",
            },
            {
                "bol_id": 2,
                "bol_number": "2",
                "user_name": "ana",
                "linea": "FTL",
                "etapa": ETAPA_EN_TRANSITO,
                "third_party_name": "Client B",
                "lane": "NJ - FL",
                "bill_to_amount": 300.0,
                "cost_amount": 200.0,
                "cost_source": "Estimado",
                "track_book_date": "2026-08-20",
                "pickup_date_estimated": "2026-08-21",
                "delivery_date_estimated": "2026-08-25",
                "track_last_status_internal": "SHIPMENT IS IN TRANSIT",
                "vendor_name": "Carrier 2",
            },
        ]
    )
    prepared = prepare_brokerage_frame(df)
    august = build_summary(
        prepared,
        mode="ALL",
        comercial="ALL",
        date_from="2026-08-01",
        date_to="2026-08-31",
    )
    year = build_summary(
        prepared,
        mode="ALL",
        comercial="ALL",
        date_from="2026-01-01",
        date_to="2026-12-31",
    )
    assert august["facturado"] == 300.0
    assert august["promedioMensual"] == 300.0
    assert year["promedioMensual"] == 200.0


def test_meta_defaults_current_month_year() -> None:
    from datetime import date

    from services.brokerage_analysis import build_meta_from_frame

    meta = build_meta_from_frame(_sample_df())
    today = date.today()
    assert meta["defaultFilters"]["year"] == today.year
    assert meta["defaultFilters"]["month"] == today.month
    assert meta["defaultFilters"]["bdm"] == "ALL"
    assert meta["defaultFilters"]["assignedBdm"] == "ALL"
    assert "bdms" in meta
    assert "assignedBdms" in meta
    assert today.year in meta["years"]


def test_us_state_map_aggregates() -> None:
    from services.brokerage_analysis import build_top_lanes, build_us_state_map

    df = _sample_df()
    df["consignee_state"] = ["FL", "TX"]
    df["profit_usd_actual"] = [20.0, 100.0]
    df["lane"] = ["FL - TX", "FL - TX"]
    df["total_weight"] = [100.0, 300.0]
    df["total_pieces"] = [2.0, 8.0]
    mapped = build_us_state_map(df)
    by_name = {r["state"]: r for r in mapped["states"]}
    assert by_name["Florida"]["count"] == 1
    assert by_name["Florida"]["revenue"] == 100.0
    assert by_name["Florida"]["profit"] == 20.0
    assert by_name["Texas"]["count"] == 1
    lanes = build_top_lanes(df)
    assert len(lanes["rows"]) == 1
    row = lanes["rows"][0]
    assert row["lane"] == "FL - TX"
    assert row["count"] == 2
    assert row["totalWeight"] == 400.0
    assert row["totalPieces"] == 10.0
    assert row["profit"] == 120.0
    assert row["profitOrder"] == 60.0
    assert row["profitWeight"] == 0.3
    assert row["profitPieces"] == 12.0
    assert row["profitPct"] == 0.2


def test_booking_rows_sorted_by_days() -> None:
    booking = build_booking_rows(_sample_df(), mode="ALL", comercial="ALL")
    assert booking["count"] == 1
    assert booking["rows"][0]["bolId"] == 1
    assert booking["usdRisk"] == 100.0
