"""Métricas operativas para ``analytics.overview_order_line`` (tiempos, prioridad, zona horaria)."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

OPERATIONAL_TZ = ZoneInfo("America/New_York")
MINTSOFT_TO_MIAMI_OFFSET_HOURS = 5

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
_PRIORITY_2 = "Priority 2"
_PRIORITY_3 = "Priority 3"
_PRIORITY_URGENT = "Priority Urgent"

PRIORITY_TIER_ORDER: tuple[str, ...] = (
    _PRIORITY_URGENT,
    _PRIORITY_1,
    _PRIORITY_2,
    _PRIORITY_3,
)

_SHIFT_FIELDS = (
    "atnewdate",
    "orderdate",
    "pickingstarttime",
    "pickingfinishtime",
    "despatchdate",
)

_REQUIRED_DATE_FIELDS = (
    "requireddeliverydate",
    "requireddespatchdate",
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


def _mintsoft_wall_clock(value: datetime | None) -> datetime | None:
    """Hora naive tal como la muestra Mintsoft (sin conversión de zona)."""
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.replace(tzinfo=None, microsecond=0)
    return value.replace(microsecond=0)


def parse_mintsoft_timestamp(value: datetime | None) -> datetime | None:
    """
    Fechas requeridas (REQ. DELIVERY / REQ. DESPATCH): conservan la hora Mintsoft
    y se etiquetan en zona Miami sin restar horas.
    """
    wall = _mintsoft_wall_clock(value)
    if wall is None:
        return None
    return wall.replace(tzinfo=OPERATIONAL_TZ)


def shift_to_operational_time(value: datetime | None) -> datetime | None:
    """Convierte hora Mintsoft → hora almacén Miami (resta 5 h)."""
    wall = _mintsoft_wall_clock(value)
    if wall is None:
        return None
    shifted = wall - timedelta(hours=MINTSOFT_TO_MIAMI_OFFSET_HOURS)
    return shifted.replace(tzinfo=OPERATIONAL_TZ)


def format_operational_timestamp(value: datetime | None) -> str | None:
    """Formatea un timestamp de BD en hora operativa para UI."""
    ops = _as_operational_datetime(value)
    if ops is None:
        return None
    return ops.strftime("%Y-%m-%d %H:%M:%S")


def _as_operational_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).astimezone(OPERATIONAL_TZ)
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


def format_average_hours(hours: float | None, *, include_prefix: bool = True) -> str | None:
    if hours is None:
        return None
    total_seconds = int(round(hours * 3600))
    formatted = format_duration_seconds(total_seconds)
    if not formatted:
        return None
    return f"Ø {formatted}" if include_prefix else formatted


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


def _priority_reference_date(record: dict[str, Any]) -> datetime | None:
    client = str(record.get("clientshortname") or record.get("client_shortname") or "").strip().upper()
    if client == _BENECASA_CLIENT:
        return record.get("requireddeliverydate") or record.get("required_delivery_date")
    return record.get("requireddespatchdate") or record.get("required_despatch_date")


def priority_highlight_tier(priority: str | None) -> str | None:
    """Map priority label → grid/card color tier (red, yellow, green)."""
    if priority in (_PRIORITY_URGENT, _PRIORITY_1):
        return "red"
    if priority == _PRIORITY_2:
        return "yellow"
    if priority == _PRIORITY_3:
        return "green"
    return None


def compute_priority(
    record: dict[str, Any],
    *,
    today: date | None = None,
) -> str:
    run_day = today or operational_today()
    reference = _priority_reference_date(record)
    reference_day = _date_in_operational_tz(reference)

    if reference_day is None:
        return _PRIORITY_2
    if reference_day < run_day:
        return _PRIORITY_URGENT
    if reference_day == run_day:
        return _PRIORITY_1
    return _PRIORITY_3


def enrich_orders_new_record(
    record: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Aplica zona horaria operativa, tiempos derivados y prioridad."""
    enriched = dict(record)

    for field in _SHIFT_FIELDS:
        enriched[field] = shift_to_operational_time(enriched.get(field))

    for field in _REQUIRED_DATE_FIELDS:
        enriched[field] = parse_mintsoft_timestamp(enriched.get(field))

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
