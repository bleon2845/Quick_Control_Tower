"""Detecta citas que chocan con un cambio de configuración."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.site_time import to_local


@dataclass(frozen=True, slots=True)
class ActiveAppointmentImpact:
    number: str
    start_utc: datetime
    end_utc: datetime
    suggested_dock_id: int | None


def appointments_outside_weekly_hours(
    appointments: tuple[ActiveAppointmentImpact, ...],
    windows: tuple[OperatingWindow, ...],
    tz: ZoneInfo,
) -> tuple[str, ...]:
    """Números de citas cuyo slot local no cabe en las ventanas nuevas."""
    by_weekday = {window.weekday: window for window in windows}
    affected: list[str] = []
    for item in appointments:
        start_local = to_local(item.start_utc, tz)
        end_local = to_local(item.end_utc, tz)
        if start_local.date() != end_local.date():
            affected.append(item.number)
            continue
        window = by_weekday.get(start_local.weekday())
        if window is None:
            affected.append(item.number)
            continue
        start_t = time(start_local.hour, start_local.minute, start_local.second)
        end_t = time(end_local.hour, end_local.minute, end_local.second)
        if start_t < window.opens_at or end_t > window.closes_at:
            affected.append(item.number)
    return tuple(affected)


def appointments_on_local_day(
    appointments: tuple[ActiveAppointmentImpact, ...],
    day: date,
    tz: ZoneInfo,
) -> tuple[str, ...]:
    return tuple(
        item.number
        for item in appointments
        if to_local(item.start_utc, tz).date() == day
    )


def appointments_on_dock(
    appointments: tuple[ActiveAppointmentImpact, ...],
    dock_id: int,
) -> tuple[str, ...]:
    return tuple(
        item.number
        for item in appointments
        if item.suggested_dock_id == dock_id
    )
