"""Inicios libres de 15 en 15 minutos para un día local."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Sequence
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.conflicts import BookedSlot, find_conflicts
from qct.modules.yms.domain.dock import Direction, Dock, DockKind
from qct.modules.yms.domain.errors import InvalidSlot, NonexistentLocalTime
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.site_closure import SiteClosure
from qct.modules.yms.domain.slot import SLOT_STEP_MINUTES, Slot


@dataclass(frozen=True, slots=True)
class AvailableStart:
    start_utc: datetime
    duration_minutes: int
    dock_ids: tuple[int, ...]
    ramp_ids: tuple[int, ...] = ()


def available_starts(
    windows: Sequence[OperatingWindow],
    docks: Sequence[Dock],
    booked: Sequence[BookedSlot],
    day: date,
    duration_minutes: int,
    tz: ZoneInfo,
    now: datetime,
    *,
    closures: Sequence[SiteClosure] = (),
    allow_ramp_only: bool = False,
) -> tuple[AvailableStart, ...]:
    """Inicios de ``duration_minutes`` dentro de la ventana del día.

    Excluye inicios anteriores a ``now``, horas locales inexistentes (DST)
    y días con cierre. ``dock_ids`` solo incluye kind dock; ``ramp_ids`` kind ramp.
    Un inicio existe si hay muelle libre o, con ``allow_ramp_only``, rampa libre.
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if duration_minutes < SLOT_STEP_MINUTES or duration_minutes % SLOT_STEP_MINUTES != 0:
        raise InvalidSlot(
            f"duration must be a positive multiple of {SLOT_STEP_MINUTES} minutes"
        )

    if any(closure.closed_on == day for closure in closures):
        return ()

    now_utc = now.astimezone(timezone.utc)
    weekday = day.weekday()
    window = next((item for item in windows if item.weekday == weekday), None)
    if window is None:
        return ()

    active = tuple(
        dock for dock in docks if dock.is_active and dock.can_serve(Direction.INBOUND)
    )
    dock_kind = tuple(dock for dock in active if dock.kind is DockKind.DOCK)
    ramp_kind = tuple(dock for dock in active if dock.kind is DockKind.RAMP)
    booked_tuple = tuple(booked)
    results: list[AvailableStart] = []

    cursor = datetime(
        day.year,
        day.month,
        day.day,
        window.opens_at.hour,
        window.opens_at.minute,
        0,
        0,
    )
    last_start = (
        datetime(
            day.year,
            day.month,
            day.day,
            window.closes_at.hour,
            window.closes_at.minute,
            0,
            0,
        )
        - timedelta(minutes=duration_minutes)
    )

    while cursor <= last_start:
        try:
            slot = Slot.from_local(cursor, duration_minutes, tz)
        except (NonexistentLocalTime, InvalidSlot):
            cursor += timedelta(minutes=SLOT_STEP_MINUTES)
            continue

        if slot.start_utc < now_utc:
            cursor += timedelta(minutes=SLOT_STEP_MINUTES)
            continue

        free_docks = tuple(
            dock.id
            for dock in dock_kind
            if not find_conflicts(dock.id, slot, booked_tuple)
        )
        free_ramps = tuple(
            dock.id
            for dock in ramp_kind
            if not find_conflicts(dock.id, slot, booked_tuple)
        )
        if free_docks or (allow_ramp_only and free_ramps):
            results.append(
                AvailableStart(
                    start_utc=slot.start_utc,
                    duration_minutes=duration_minutes,
                    dock_ids=free_docks,
                    ramp_ids=free_ramps,
                )
            )
        cursor += timedelta(minutes=SLOT_STEP_MINUTES)

    return tuple(results)
