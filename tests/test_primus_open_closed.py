"""Tests partición Primus open / closed."""

from __future__ import annotations

from datetime import date, datetime

from services.etl.primus_open_closed import (
    TERMINAL_STATUSES,
    booking_to_partition_params,
    bookings_excluding_closed_ids,
    canonical_closed_status,
    is_terminal_status,
    resolve_open_sync_date_from,
)


def test_terminal_statuses_include_canceled_variants() -> None:
    assert is_terminal_status("INVOICED")
    assert is_terminal_status("CANCELED")
    assert is_terminal_status("CANCELED BY CARRIER")
    assert is_terminal_status("cancelled")
    assert is_terminal_status("CANCELLED BY CARRIER")
    assert not is_terminal_status("ETA TO SHIPPER")
    assert not is_terminal_status("READY TO INVOICE")
    assert "INVOICED" in TERMINAL_STATUSES


def test_canonical_closed_status() -> None:
    assert canonical_closed_status("CANCELLED") == "CANCELED"
    assert canonical_closed_status("CANCELLED BY CARRIER") == "CANCELED BY CARRIER"
    assert canonical_closed_status("INVOICED") == "INVOICED"


def test_booking_to_partition_params_extracts_status() -> None:
    params = booking_to_partition_params(
        {
            "BOLId": 99,
            "BOLNumber": "BL99",
            "shipmentMode": "LTL",
            "userName": "rep",
            "thirdParty": {"name": "Acme"},
            "trackingInformation": {
                "bookDate": "2025-12-18 10:00:00",
                "lastStatusInternal": "ETA TO SHIPPER",
                "lastStatusExternal": "IN TRANSIT",
            },
            "accountingInformation": {
                "invoiceAmount": 0,
                "customerQuoteAmount": 150.5,
            },
        }
    )
    assert params is not None
    assert params["bol_id"] == 99
    assert params["last_status_internal"] == "ETA TO SHIPPER"
    assert params["bill_to_amount"] == 150.5
    assert isinstance(params["book_date"], datetime)


def test_bookings_excluding_closed_ids() -> None:
    rows = [
        {"BOLId": 1, "BOLNumber": "A"},
        {"BOLId": 2, "BOLNumber": "B"},
        {"BOLId": 3, "BOLNumber": "C"},
    ]
    out = bookings_excluding_closed_ids(rows, {2})
    assert [r["BOLId"] for r in out] == [1, 3]


def test_resolve_open_sync_uses_fallback_when_no_open(monkeypatch) -> None:
    import services.etl.primus_open_closed as mod

    monkeypatch.setattr(mod, "get_oldest_open_book_date", lambda eng=None: None)
    got = resolve_open_sync_date_from(today=date(2026, 8, 18), fallback_days=10)
    assert got == date(2026, 8, 9)


def test_resolve_open_sync_uses_oldest_open(monkeypatch) -> None:
    import services.etl.primus_open_closed as mod

    monkeypatch.setattr(
        mod,
        "get_oldest_open_book_date",
        lambda eng=None: date(2025, 12, 18),
    )
    got = resolve_open_sync_date_from(today=date(2026, 8, 18), fallback_days=10)
    assert got == date(2025, 12, 18)
