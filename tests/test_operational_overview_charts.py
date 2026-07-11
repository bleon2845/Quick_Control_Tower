"""Tests for operational overview chart helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from services.operational_overview_charts import (
    build_picking_hourly_profile,
    build_section_overview_totals,
    build_unprocessed_order_arrival_profile,
)
from services.operational_overview_metrics import OPERATIONAL_TZ

BOGOTA = OPERATIONAL_TZ


def test_build_section_overview_totals_distinct_orders() -> None:
    rows = [
        {"orderNumber": "A-1", "qtyUnits": 10},
        {"orderNumber": "A-1", "qtyUnits": 5},
        {"orderNumber": "B-2", "qtyUnits": 3},
    ]
    totals = build_section_overview_totals(rows)
    assert totals == {"orderCount": 2, "lineCount": 3, "unitCount": 18.0}


def test_build_picking_hourly_profile_counts_today_only() -> None:
    today = datetime(2026, 7, 10, 12, 0, tzinfo=BOGOTA)
    start_local = datetime(2026, 7, 10, 11, 29, 15, tzinfo=BOGOTA)
    finish_local = datetime(2026, 7, 10, 13, 20, 21, tzinfo=BOGOTA)
    yesterday_local = datetime(2026, 7, 9, 11, 29, 15, tzinfo=BOGOTA)

    raw_rows = [
        {
            "picking_start_time": start_local.astimezone(timezone.utc),
            "picking_finish_time": finish_local.astimezone(timezone.utc),
        },
        {"picking_start_time": yesterday_local.astimezone(timezone.utc), "picking_finish_time": None},
    ]

    profile = build_picking_hourly_profile(raw_rows, now=today)
    assert profile["date"] == "2026-07-10"
    assert profile["availableDates"] == ["2026-07-09", "2026-07-10"]

    today_hourly = profile["byHourByDate"]["2026-07-10"]
    start_series = next(item for item in today_hourly["series"] if item["status"] == "PICKING_START")
    finish_series = next(item for item in today_hourly["series"] if item["status"] == "PICKING_FINISH")
    assert start_series["data"][11] == 1
    assert sum(start_series["data"]) == 1
    assert finish_series["data"][13] == 1
    assert sum(finish_series["data"]) == 1

    yesterday_hourly = profile["byHourByDate"]["2026-07-09"]
    yesterday_start = next(
        item for item in yesterday_hourly["series"] if item["status"] == "PICKING_START"
    )
    assert yesterday_start["data"][11] == 1


def test_build_unprocessed_order_arrival_profile_groups_by_date_and_hour() -> None:
    order_a = datetime(2026, 7, 10, 17, 40, 53, tzinfo=BOGOTA)
    order_b = datetime(2026, 7, 10, 17, 55, 12, tzinfo=BOGOTA)
    order_c = datetime(2026, 7, 11, 8, 15, 0, tzinfo=BOGOTA)

    raw_rows = [
        {
            "status_name": "NEW",
            "order_date": order_a.astimezone(timezone.utc),
        },
        {
            "status_name": "NEW",
            "order_date": order_b.astimezone(timezone.utc),
        },
        {
            "status_name": "AWAITINGPICKING",
            "order_date": order_b.astimezone(timezone.utc),
        },
        {
            "status_name": "DESPATCHED",
            "order_date": order_c.astimezone(timezone.utc),
        },
    ]

    profile = build_unprocessed_order_arrival_profile(raw_rows)
    assert profile["availableDates"] == ["2026-07-10"]
    assert profile["byDate"]["categories"] == ["2026-07-10"]

    new_series = next(item for item in profile["byDate"]["series"] if item["status"] == "NEW")
    awaiting_series = next(
        item for item in profile["byDate"]["series"] if item["status"] == "AWAITINGPICKING"
    )
    assert new_series["data"] == [2]
    assert awaiting_series["data"] == [1]

    hourly = profile["byHourByDate"]["2026-07-10"]
    assert hourly["categories"][17] == "17:00"
    assert next(item for item in hourly["series"] if item["status"] == "NEW")["data"][17] == 2
    assert (
        next(item for item in hourly["series"] if item["status"] == "AWAITINGPICKING")["data"][17]
        == 1
    )
