"""Métricas operativas para ``mintsoft_orders_new`` (tiempos, prioridad, zona horaria)."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

OPERATIONAL_TZ = ZoneInfo("America/Bogota")
OPERATIONAL_UTC_OFFSET_HOURS = 6

OPERATIONAL_OVERVIEW_STATUS_ORDER: tuple[str, ...] = (
    "FRAUDRISK",
    "ONBACKORDER",
    "NEW",
    "PRINTED",
    "AWAITINGPICKING",
    "PICKINGSTARTED",
    "PICKED",
    "PACKED",
    "DESPATCHED",
)

_WAITING_TO_NOW_STATUSES = frozenset(
    {"FRAUDRISK", "NEW", "PRINTED", "ONBACKORDER", "AWAITINGPICKING"}
)
_WAITING_TO_PICKING_START_STATUSES = frozenset(
    {"PICKINGSTARTED", "PICKED", "PACKED", "DESPATCHED"}
)
_PICKING_ACTIVE_STATUSES = frozenset({"PICKINGSTARTED"})
_PICKING_FROZEN_STATUSES = frozenset({"PICKED", "PACKED", "DESPATCHED"})
_PACKING_ACTIVE_STATUSES = frozenset({"PICKED", "PACKED"})

_PRIORITY_STATUSES = frozenset({"ONBACKORDER", "NEW", "AWAITINGPICKING"})
_BENECASA_CLIENT = "BENECASA"

_PRIORITY_1 = "Priority 1"
_PRIORITY_URGENT = "Priority Urgent"

_SHIFT_FIELDS = (
    "atnewdate",
    "orderdate",
    "pickingstarttime",
    "pickingfinishtime",
    "despatchdate",
)

_STATUS_AVG_METRIC: dict[str, str] = {
    "FRAUDRISK": "waitingtime",
    "ONBACKORDER": "waitingtime",
    "NEW": "waitingtime",
    "PRINTED": "waitingtime",
    "AWAITINGPICKING": "waitingtime",
    "PICKINGSTARTED": "pickingtime",
    "PICKED": "packingtime",
    "PACKED": "packingtime",
}

_DURATION_HMS_RE = re.compile(r"^(\d+):(\d{2}):(\d{2})$")
_DURATION_LEGACY_RE = re.compile(r"(?:(\d+)h)?\s*(?:(\d+)m)?", re.IGNORECASE)


def operational_today(now: datetime | None = None) -> date:
    current = now or datetime.now(OPERATIONAL_TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=OPERATIONAL_TZ)
    else:
        current = current.astimezone(OPERATIONAL_TZ)
    return current.date()


def shift_to_operational_time(value: datetime | None) -> datetime | None:
    """Resta 6 h (UTC) y fija zona operativa para alinear con la operación."""
    if value is None:
        return None
    ts = value
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    else:
        ts = ts.astimezone(timezone.utc)
    shifted = ts - timedelta(hours=OPERATIONAL_UTC_OFFSET_HOURS)
    return shifted.replace(tzinfo=OPERATIONAL_TZ)


def _as_operational_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=OPERATIONAL_TZ)
    return value.astimezone(OPERATIONAL_TZ)


def _date_in_operational_tz(value: datetime | None) -> date | None:
    shifted = _as_operational_datetime(value)
    return shifted.date() if shifted is not None else None


def format_duration_seconds(total_seconds: int) -> str | None:
    """Formato ``hh:mm:ss`` para columnas de tiempo operativo."""
    if total_seconds < 0:
        return None
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_duration_minutes(total_minutes: int) -> str | None:
    """Compatibilidad: delega en ``format_duration_seconds``."""
    return format_duration_seconds(total_minutes * 60)


def parse_duration_text(value: str | None) -> float | None:
    """Convierte ``hh:mm:ss`` (o legado ``2h 15m``) → horas decimales."""
    if not value or not str(value).strip():
        return None
    raw = str(value).strip()
    hms = _DURATION_HMS_RE.match(raw)
    if hms:
        hours = int(hms.group(1))
        minutes = int(hms.group(2))
        seconds = int(hms.group(3))
        return hours + minutes / 60.0 + seconds / 3600.0
    legacy = _DURATION_LEGACY_RE.match(raw)
    if legacy:
        hours = int(legacy.group(1) or 0)
        minutes = int(legacy.group(2) or 0)
        return hours + minutes / 60.0
    return None


def format_average_hours(hours: float | None) -> str | None:
    if hours is None:
        return None
    total_seconds = int(round(hours * 3600))
    formatted = format_duration_seconds(total_seconds)
    return f"Ø {formatted}" if formatted else None


def _duration_seconds_between(
    start: datetime | None,
    end: datetime | None,
) -> int | None:
    if start is None or end is None:
        return None
    start_ops = _as_operational_datetime(start)
    end_ops = _as_operational_datetime(end)
    if start_ops is None or end_ops is None:
        return None
    delta = end_ops - start_ops
    return max(int(delta.total_seconds()), 0)


def _duration_minutes_between(
    start: datetime | None,
    end: datetime | None,
) -> int | None:
    seconds = _duration_seconds_between(start, end)
    if seconds is None:
        return None
    return seconds // 60


def compute_waitingtime_seconds(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> int | None:
    status = str(record.get("order_status_name") or "").strip().upper()
    order_date = record.get("orderdate")
    picking_start = record.get("pickingstarttime")
    current = now or datetime.now(OPERATIONAL_TZ)

    if status in _WAITING_TO_NOW_STATUSES:
        return _duration_seconds_between(order_date, current)
    if status in _WAITING_TO_PICKING_START_STATUSES:
        return _duration_seconds_between(order_date, picking_start)
    return None


def compute_pickingtime_seconds(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> int | None:
    status = str(record.get("order_status_name") or "").strip().upper()
    picking_start = record.get("pickingstarttime")
    picking_finish = record.get("pickingfinishtime")
    current = now or datetime.now(OPERATIONAL_TZ)

    if status in _PICKING_ACTIVE_STATUSES:
        return _duration_seconds_between(picking_start, current)
    if status in _PICKING_FROZEN_STATUSES:
        return _duration_seconds_between(picking_start, picking_finish)
    return None


def compute_packingtime_seconds(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> int | None:
    status = str(record.get("order_status_name") or "").strip().upper()
    if status not in _PACKING_ACTIVE_STATUSES:
        return None
    picking_finish = record.get("pickingfinishtime")
    current = now or datetime.now(OPERATIONAL_TZ)
    return _duration_seconds_between(picking_finish, current)


def compute_waitingtime_minutes(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> int | None:
    seconds = compute_waitingtime_seconds(record, now=now)
    return None if seconds is None else seconds // 60


def compute_pickingtime_minutes(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> int | None:
    seconds = compute_pickingtime_seconds(record, now=now)
    return None if seconds is None else seconds // 60


def compute_packingtime_minutes(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> int | None:
    seconds = compute_packingtime_seconds(record, now=now)
    return None if seconds is None else seconds // 60


def compute_priority(
    record: dict[str, Any],
    *,
    today: date | None = None,
) -> str | None:
    status = str(record.get("order_status_name") or "").strip().upper()
    if status not in _PRIORITY_STATUSES:
        return None

    run_day = today or operational_today()
    client = str(record.get("clientshortname") or "").strip().upper()

    urgent = False
    priority_one = False

    req_despatch = record.get("requireddespatchdate")
    despatch_day = _date_in_operational_tz(req_despatch)
    if despatch_day is None or despatch_day == run_day:
        priority_one = True
    elif despatch_day < run_day:
        urgent = True

    if client == _BENECASA_CLIENT:
        req_delivery = record.get("requireddeliverydate")
        delivery_day = _date_in_operational_tz(req_delivery)
        if delivery_day is None or delivery_day == run_day:
            priority_one = True
        elif delivery_day < run_day:
            urgent = True

    if urgent:
        return _PRIORITY_URGENT
    if priority_one:
        return _PRIORITY_1
    return None


def enrich_orders_new_record(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Aplica zona horaria operativa, tiempos derivados y prioridad."""
    enriched = dict(record)

    for field in _SHIFT_FIELDS:
        enriched[field] = shift_to_operational_time(enriched.get(field))

    waiting_seconds = compute_waitingtime_seconds(enriched, now=now)
    picking_seconds = compute_pickingtime_seconds(enriched, now=now)
    packing_seconds = compute_packingtime_seconds(enriched, now=now)

    enriched["waitingtime"] = (
        format_duration_seconds(waiting_seconds) if waiting_seconds is not None else None
    )
    enriched["pickingtime"] = (
        format_duration_seconds(picking_seconds) if picking_seconds is not None else None
    )
    enriched["packingtime"] = (
        format_duration_seconds(packing_seconds) if packing_seconds is not None else None
    )
    enriched["priority"] = compute_priority(enriched, today=operational_today(now))

    return enriched


def enrich_orders_new_records(
    records: list[dict[str, Any]],
    *,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    current = now or datetime.now(OPERATIONAL_TZ)
    return [enrich_orders_new_record(record, now=current) for record in records]


def average_metric_hours_for_status(
    status: str,
    duration_values: list[str | None],
) -> float | None:
    metric_field = _STATUS_AVG_METRIC.get(status.upper())
    if not metric_field:
        return None
    hours = [parse_duration_text(value) for value in duration_values]
    valid = [value for value in hours if value is not None]
    if not valid:
        return None
    return sum(valid) / len(valid)
