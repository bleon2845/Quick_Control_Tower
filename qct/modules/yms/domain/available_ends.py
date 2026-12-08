"""Horas finales válidas dado un inicio (duración mínima/paso + muelle libre)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Sequence
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.conflicts import BookedSlot, find_conflicts
from qct.modules.yms.domain.dock import Direction, Dock, DockKind
from qct.modules.yms.domain.duration import duration_options, validate_appointment_duration
from qct.modules.yms.domain.errors import InvalidSlot, NonexistentLocalTime
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.site_closure import SiteClosure
from qct.modules.yms.domain.site_time import to_local
from qct.modules.yms.domain.slot import SLOT_STEP_MINUTES, Slot


def available_end_times(
    *,
    windows: Sequence[OperatingWindow],
    docks: Sequence[Dock],
    booked: Sequence[BookedSlot],
    day: date,
    start_utc: datetime,
    tz: ZoneInfo,
    now: datetime,
    min_appointment_minutes: int,
    duration_step_minutes: int,
    closures: Sequence[SiteClosure] = (),
    direction: Direction = Direction.INBOUND,
) -> tuple[datetime, ...]:
    """UTC end times válidos para ``start_utc`` ese día local.

    Solo muelles ``kind=dock``. El inicio debe caer en el día y alineado a 15 min.
    """
    if now.tzinfo is None or start_utc.tzinfo is None:
        raise ValueError("datetimes must be timezone-aware")
    if any(closure.closed_on == day for closure in closures):
        return ()

    start = start_utc.astimezone(timezone.utc)
    local_start = to_local(start, tz)
    if local_start.date() != day:
        raise InvalidSlot("start_at must fall on the requested local day")
    if (
        local_start.minute % SLOT_STEP_MINUTES != 0
        or local_start.second != 0
        or local_start.microsecond != 0
    ):
        raise InvalidSlot("start_at must align to 15-minute steps")
    if start < now.astimezone(timezone.utc):
        return ()

    weekday = day.weekday()
    window = next((item for item in windows if item.weekday == weekday), None)
    if window is None:
        return ()

    closes_local = datetime(
        day.year,
        day.month,
        day.day,
        window.closes_at.hour,
        window.closes_at.minute,
        0,
        0,
    )
    max_end_local = closes_local
    max_minutes = int(
        (
            datetime(
                day.year,
                day.month,
                day.day,
                window.closes_at.hour,
                window.closes_at.minute,
            )
            - datetime(
                day.year,
                day.month,
                day.day,
                local_start.hour,
                local_start.minute,
            )
        ).total_seconds()
        // 60
    )
    options = duration_options(
        min_appointment_minutes=min_appointment_minutes,
        duration_step_minutes=duration_step_minutes,
        max_minutes=max_minutes,
    )
    active_docks = tuple(
        dock
        for dock in docks
        if dock.is_active
        and dock.kind is DockKind.DOCK
        and dock.can_serve(direction)
    )
    booked_tuple = tuple(booked)
    ends: list[datetime] = []
    for duration in options:
        try:
            validate_appointment_duration(
                duration,
                min_appointment_minutes=min_appointment_minutes,
                duration_step_minutes=duration_step_minutes,
            )
            slot = Slot(start_utc=start, end_utc=start + timedelta(minutes=duration))
        except (InvalidSlot, NonexistentLocalTime):
            continue
        end_local = to_local(slot.end_utc, tz)
        if end_local.date() != day:
            continue
        if datetime(
            end_local.year,
            end_local.month,
            end_local.day,
            end_local.hour,
            end_local.minute,
        ) > max_end_local:
            continue
        if any(
            not find_conflicts(dock.id, slot, booked_tuple) for dock in active_docks
        ):
            ends.append(slot.end_utc)
    return tuple(ends)
