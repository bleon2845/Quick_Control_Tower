"""Tests for operational overview metric helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from services.etl.sync_mintsoft_orders_new import _coerce_timestamp
from services.operational_overview_metrics import (
    MINTSOFT_TO_MIAMI_OFFSET_HOURS,
    OPERATIONAL_TZ,
    compute_priority,
    enrich_orders_new_record,
    format_average_hours,
    format_operational_timestamp,
    parse_duration_text,
    parse_mintsoft_timestamp,
    shift_to_operational_time,
)

TZ = OPERATIONAL_TZ


def test_format_duration_seconds_hms() -> None:
    from services.operational_overview_metrics import format_duration_seconds

    assert format_duration_seconds(9000) == "02:30:00"
    assert format_duration_seconds(0) == "00:00:00"
    assert format_average_hours(2.5) == "Ø 02:30:00"


def test_parse_duration_text_hms_and_legacy() -> None:
    assert parse_duration_text("02:30:00") == 2.5
    assert parse_duration_text("2h 15m") == 2.25


def test_shift_to_operational_time_subtracts_five_hours_for_miami() -> None:
    raw = datetime(2026, 7, 10, 22, 40, 53)
    shifted = shift_to_operational_time(raw)
    assert shifted == datetime(2026, 7, 10, 17, 40, 53, tzinfo=TZ)


def test_parse_mintsoft_timestamp_keeps_required_dates_without_shift() -> None:
    raw = datetime(2026, 7, 8, 17, 45, 27)
    parsed = parse_mintsoft_timestamp(raw)
    assert parsed == datetime(2026, 7, 8, 17, 45, 27, tzinfo=TZ)


def test_coerce_timestamp_returns_naive_wall_clock() -> None:
    parsed = _coerce_timestamp("2026-07-10T22:40:53.3848114")
    assert parsed == datetime(2026, 7, 10, 22, 40, 53)
    assert parsed.tzinfo is None


def test_enrich_order_276288_orderdate_miami_shift() -> None:
    enriched = enrich_orders_new_record(
        {
            "order_status_name": "PACKED",
            "orderdate": _coerce_timestamp("2026-07-07T18:45:36.3848114"),
            "pickingstarttime": None,
            "pickingfinishtime": None,
            "requireddespatchdate": _coerce_timestamp("2026-07-08T17:45:27.9688516"),
            "requireddeliverydate": None,
            "atnewdate": None,
            "despatchdate": None,
            "clientshortname": "KERAMER",
        },
        now=datetime(2026, 7, 10, 19, 25, 8, tzinfo=TZ),
    )
    assert enriched["orderdate"] == datetime(2026, 7, 7, 13, 45, 36, tzinfo=TZ)
    assert enriched["requireddespatchdate"] == datetime(2026, 7, 8, 17, 45, 27, tzinfo=TZ)


def test_format_operational_timestamp_from_db_utc() -> None:
    miami = datetime(2026, 7, 10, 17, 40, 53, tzinfo=TZ)
    stored_utc = miami.astimezone(timezone.utc)
    assert format_operational_timestamp(stored_utc) == "2026-07-10 17:40:53"


def test_waitingtime_for_new_uses_orderdate_to_now() -> None:
    now = datetime(2026, 7, 8, 20, 30, tzinfo=TZ)
    record = {
        "order_status_name": "NEW",
        "orderdate": datetime(2026, 7, 8, 23, 45, 36),
        "pickingstarttime": None,
        "pickingfinishtime": None,
        "clientshortname": "LANDERS",
        "requireddespatchdate": None,
        "requireddeliverydate": None,
        "atnewdate": None,
        "despatchdate": None,
    }
    enriched = enrich_orders_new_record(record, now=now)
    assert enriched["waitingtime"] == "01:44:24"
    assert enriched["pickingtime"] is None
    assert enriched["packingtime"] is None


def test_pickingtime_for_picked_uses_start_to_finish() -> None:
    now = datetime(2026, 7, 8, 16, 0, tzinfo=TZ)
    record = {
        "order_status_name": "PICKED",
        "orderdate": datetime(2026, 7, 8, 15, 0),
        "pickingstarttime": datetime(2026, 7, 8, 19, 0),
        "pickingfinishtime": datetime(2026, 7, 8, 20, 0),
        "clientshortname": "LANDERS",
        "requireddespatchdate": None,
        "requireddeliverydate": None,
        "atnewdate": None,
        "despatchdate": None,
    }
    enriched = enrich_orders_new_record(record, now=now)
    assert enriched["pickingtime"] == "01:00:00"
    assert enriched["packingtime"] == "01:00:00"


def test_priority_urgent_when_required_despatch_in_past() -> None:
    now = datetime(2026, 7, 8, 12, 0, tzinfo=TZ)
    record = {
        "order_status_name": "NEW",
        "clientshortname": "LANDERS",
        "requireddespatchdate": datetime(2026, 7, 7, 17, 45, 27),
        "requireddeliverydate": None,
    }
    assert compute_priority(record, today=now.date()) == "Priority Urgent"


def test_priority_one_when_required_despatch_is_today() -> None:
    run_day = datetime(2026, 7, 8, 12, 0, tzinfo=TZ).date()
    record = {
        "clientshortname": "LANDERS",
        "requireddespatchdate": datetime(2026, 7, 8, 17, 45, 27),
    }
    assert compute_priority(record, today=run_day) == "Priority 1"


def test_priority_two_when_required_despatch_missing() -> None:
    record = {"clientshortname": "LANDERS", "requireddespatchdate": None}
    assert compute_priority(record, today=datetime(2026, 7, 8, tzinfo=TZ).date()) == "Priority 2"


def test_priority_three_when_required_despatch_in_future() -> None:
    run_day = datetime(2026, 7, 8, 12, 0, tzinfo=TZ).date()
    record = {
        "clientshortname": "LANDERS",
        "requireddespatchdate": datetime(2026, 7, 9, 17, 45, 27),
    }
    assert compute_priority(record, today=run_day) == "Priority 3"


def test_benecasa_uses_required_delivery_date() -> None:
    run_day = datetime(2026, 7, 8, 12, 0, tzinfo=TZ).date()
    record = {
        "clientshortname": "BENECASA",
        "requireddeliverydate": datetime(2026, 7, 7, 10, 0),
        "requireddespatchdate": datetime(2026, 7, 9, 17, 45, 27),
    }
    assert compute_priority(record, today=run_day) == "Priority Urgent"


def test_priority_highlight_tier_mapping() -> None:
    from services.operational_overview_metrics import priority_highlight_tier

    assert priority_highlight_tier("Priority Urgent") == "red"
    assert priority_highlight_tier("Priority 1") == "red"
    assert priority_highlight_tier("Priority 2") == "yellow"
    assert priority_highlight_tier("Priority 3") == "green"


def test_miami_offset_is_five_hours() -> None:
    assert MINTSOFT_TO_MIAMI_OFFSET_HOURS == 5
