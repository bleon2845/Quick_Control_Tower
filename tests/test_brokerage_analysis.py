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


def test_booking_rows_sorted_by_days() -> None:
    booking = build_booking_rows(_sample_df(), mode="ALL", comercial="ALL")
    assert booking["count"] == 1
    assert booking["rows"][0]["bolId"] == 1
    assert booking["usdRisk"] == 100.0
