"""Tests for Operational Overview metrics."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from services.operational_overview_metrics import (
    compute_priority,
    enrich_orders_new_record,
    format_average_hours,
    format_duration_seconds,
    operational_today,
    parse_duration_text,
    shift_to_operational_time,
)

TZ = ZoneInfo("America/Bogota")


def test_shift_to_operational_time_subtracts_six_hours() -> None:
    utc = datetime(2026, 7, 8, 18, 0, tzinfo=timezone.utc)
    shifted = shift_to_operational_time(utc)
    assert shifted is not None
    assert shifted.tzinfo == TZ
    assert shifted.hour == 12


def test_waitingtime_for_new_uses_orderdate_to_now() -> None:
    now = datetime(2026, 7, 8, 14, 30, tzinfo=TZ)
    record = {
        "order_status_name": "NEW",
        "orderdate": datetime(2026, 7, 8, 18, 0, tzinfo=timezone.utc),
        "pickingstarttime": None,
        "pickingfinishtime": None,
        "clientshortname": "LANDERS",
        "requireddespatchdate": None,
        "requireddeliverydate": None,
        "atnewdate": None,
        "despatchdate": None,
    }
    enriched = enrich_orders_new_record(record, now=now)
    assert enriched["waitingtime"] == "02:30:00"
    assert enriched["pickingtime"] is None
    assert enriched["packingtime"] is None


def test_waitingtime_for_picked_uses_picking_start() -> None:
    record = {
        "order_status_name": "PICKED",
        "orderdate": datetime(2026, 7, 8, 8, 0, tzinfo=TZ),
        "pickingstarttime": datetime(2026, 7, 8, 10, 0, tzinfo=TZ),
        "pickingfinishtime": datetime(2026, 7, 8, 11, 0, tzinfo=TZ),
        "clientshortname": "LANDERS",
        "requireddespatchdate": None,
        "requireddeliverydate": None,
        "atnewdate": None,
        "despatchdate": None,
    }
    enriched = enrich_orders_new_record(
        record,
        now=datetime(2026, 7, 8, 15, 0, tzinfo=TZ),
    )
    assert enriched["waitingtime"] == "02:00:00"
    assert enriched["pickingtime"] == "01:00:00"


def test_priority_urgent_when_required_despatch_before_today() -> None:
    today = date(2026, 7, 8)
    record = {
        "order_status_name": "AWAITINGPICKING",
        "clientshortname": "LANDERS",
        "requireddespatchdate": datetime(2026, 7, 7, 12, 0, tzinfo=TZ),
        "requireddeliverydate": None,
    }
    assert compute_priority(record, today=today) == "Priority Urgent"


def test_priority_one_for_benecasa_delivery_today() -> None:
    today = date(2026, 7, 8)
    record = {
        "order_status_name": "NEW",
        "clientshortname": "BENECASA",
        "requireddespatchdate": datetime(2026, 7, 10, 12, 0, tzinfo=TZ),
        "requireddeliverydate": datetime(2026, 7, 8, 15, 0, tzinfo=TZ),
    }
    assert compute_priority(record, today=today) == "Priority 1"


def test_parse_duration_text_and_average_format() -> None:
    assert parse_duration_text("02:15:00") == 2.25
    assert parse_duration_text("2h 15m") == 2.25
    assert format_average_hours(2.5) == "Ø 02:30:00"
    assert format_duration_seconds(0) == "00:00:00"
