"""Gráficos y totales de overview operativo."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from services.operational_overview_metrics import (
    OPERATIONAL_OVERVIEW_STATUS_ORDER,
    _as_operational_datetime,
    operational_today,
)

_UNPROCESSED_STATUSES = frozenset(
    {"FRAUDRISK", "ONBACKORDER", "NEW", "PRINTED", "AWAITINGPICKING"}
)


def _as_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return None


def build_section_overview_totals(section_rows: list[dict[str, Any]]) -> dict[str, Any]:
    order_numbers = {
        str(row.get("orderNumber")).strip()
        for row in section_rows
        if row.get("orderNumber") not in (None, "")
    }
    return {
        "orderCount": len(order_numbers) if order_numbers else len(section_rows),
        "lineCount": len(section_rows),
        "unitCount": sum(float(row.get("qtyUnits") or 0) for row in section_rows),
    }


_PICKING_SERIES = ("PICKING_START", "PICKING_FINISH")


def build_picking_hourly_profile(
    raw_rows: list[dict[str, Any]],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Picking START/FINISH por fecha y hora (Miami), filtrado por fecha de inicio."""
    today = operational_today(now)
    series_keys = list(_PICKING_SERIES)
    date_buckets: dict[str, dict[str, int]] = {}
    hour_buckets_by_date: dict[str, dict[int, dict[str, int]]] = {}

    for raw in raw_rows:
        start_ops = _as_operational_datetime(_as_datetime(raw.get("picking_start_time")))
        if start_ops is None:
            continue

        finish_ops = _as_operational_datetime(_as_datetime(raw.get("picking_finish_time")))
        start_date = start_ops.strftime("%Y-%m-%d")

        date_counts = date_buckets.setdefault(start_date, {key: 0 for key in series_keys})
        date_counts["PICKING_START"] += 1

        date_hours = hour_buckets_by_date.setdefault(
            start_date,
            {hour: {key: 0 for key in series_keys} for hour in range(24)},
        )
        date_hours[start_ops.hour]["PICKING_START"] += 1

        if finish_ops is not None:
            date_counts["PICKING_FINISH"] += 1
            date_hours[finish_ops.hour]["PICKING_FINISH"] += 1

    dates = sorted(date_buckets.keys())
    hours = [f"{hour:02d}:00" for hour in range(24)]

    by_date_series = [
        {
            "status": series_key,
            "data": [date_buckets[date].get(series_key, 0) for date in dates],
        }
        for series_key in series_keys
    ]

    by_hour_by_date = {
        date: {
            "categories": hours,
            "series": [
                {
                    "status": series_key,
                    "data": [
                        hour_buckets_by_date[date][hour].get(series_key, 0)
                        for hour in range(24)
                    ],
                }
                for series_key in series_keys
            ],
        }
        for date in dates
    }

    return {
        "date": today.isoformat(),
        "availableDates": dates,
        "byDate": {
            "categories": dates,
            "series": by_date_series,
        },
        "byHourByDate": by_hour_by_date,
    }


def build_unprocessed_order_arrival_profile(
    raw_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Órdenes UNPROCESSED por fecha y por hora (ORDER DATE, Miami), apiladas por status."""
    statuses = [status for status in OPERATIONAL_OVERVIEW_STATUS_ORDER if status in _UNPROCESSED_STATUSES]
    date_buckets: dict[str, dict[str, int]] = {}
    hour_buckets_by_date: dict[str, dict[int, dict[str, int]]] = {}

    for raw in raw_rows:
        status = str(raw.get("status_name") or "").strip().upper()
        if status not in _UNPROCESSED_STATUSES:
            continue

        order_dt = _as_operational_datetime(_as_datetime(raw.get("order_date")))
        if order_dt is None:
            continue

        date_key = order_dt.strftime("%Y-%m-%d")
        hour = order_dt.hour

        date_counts = date_buckets.setdefault(date_key, {item: 0 for item in statuses})
        date_counts[status] = date_counts.get(status, 0) + 1

        date_hours = hour_buckets_by_date.setdefault(
            date_key,
            {item: {status: 0 for status in statuses} for item in range(24)},
        )
        date_hours[hour][status] = date_hours[hour].get(status, 0) + 1

    dates = sorted(date_buckets.keys())
    hours = [f"{hour:02d}:00" for hour in range(24)]

    by_date_series = [
        {
            "status": status,
            "data": [date_buckets[date].get(status, 0) for date in dates],
        }
        for status in statuses
    ]

    by_hour_by_date = {
        date: {
            "categories": hours,
            "series": [
                {
                    "status": status,
                    "data": [
                        hour_buckets_by_date[date][hour].get(status, 0) for hour in range(24)
                    ],
                }
                for status in statuses
            ],
        }
        for date in dates
    }

    return {
        "availableDates": dates,
        "byDate": {
            "categories": dates,
            "series": by_date_series,
        },
        "byHourByDate": by_hour_by_date,
    }
