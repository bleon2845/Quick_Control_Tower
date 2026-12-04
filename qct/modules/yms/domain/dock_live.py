"""Estado vivo de un muelle a partir de las citas del día."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Sequence

from qct.modules.yms.domain.dock import Dock
from qct.modules.yms.domain.status import AppointmentStatus


class DockLiveState(str, Enum):
    FREE = "free"
    RESERVED = "reserved"
    IN_OPERATION = "in_operation"
    OVER_TIME = "over_time"
    OUT_OF_SERVICE = "out_of_service"


@dataclass(frozen=True, slots=True)
class DockAppointmentSnapshot:
    number: str
    status: AppointmentStatus
    start_utc: datetime
    end_utc: datetime
    suggested_dock_id: int | None
    dock_id: int | None
    docked_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class DockLiveStatus:
    state: DockLiveState
    current_number: str | None
    next_number: str | None
    minutes_in_operation: int | None


def _on_dock(item: DockAppointmentSnapshot, dock_id: int) -> bool:
    effective = item.dock_id if item.dock_id is not None else item.suggested_dock_id
    return effective == dock_id


def _contains(item: DockAppointmentSnapshot, now: datetime) -> bool:
    return item.start_utc <= now < item.end_utc


def dock_live_status(
    dock: Dock,
    appointments_on_dock: Sequence[DockAppointmentSnapshot],
    now: datetime,
) -> DockLiveStatus:
    """Calcula el estado vivo del muelle. ``now`` debe ser aware UTC."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now_utc = now.astimezone(timezone.utc)

    on_dock = tuple(
        item
        for item in appointments_on_dock
        if _on_dock(item, dock.id)
    )
    upcoming = sorted(
        (item for item in on_dock if item.start_utc > now_utc),
        key=lambda item: item.start_utc,
    )
    next_number = upcoming[0].number if upcoming else None

    if not dock.is_active:
        return DockLiveStatus(
            state=DockLiveState.OUT_OF_SERVICE,
            current_number=None,
            next_number=next_number,
            minutes_in_operation=None,
        )

    at_dock = next(
        (
            item
            for item in on_dock
            if item.status is AppointmentStatus.AT_DOCK and item.dock_id == dock.id
        ),
        None,
    )
    if at_dock is not None:
        minutes: int | None = None
        if at_dock.docked_at is not None:
            minutes = max(
                0,
                int((now_utc - at_dock.docked_at.astimezone(timezone.utc)).total_seconds() // 60),
            )
        state = (
            DockLiveState.OVER_TIME
            if now_utc > at_dock.end_utc
            else DockLiveState.IN_OPERATION
        )
        return DockLiveStatus(
            state=state,
            current_number=at_dock.number,
            next_number=next_number,
            minutes_in_operation=minutes,
        )

    reserved = next(
        (
            item
            for item in on_dock
            if item.status in (AppointmentStatus.CONFIRMED, AppointmentStatus.ARRIVED)
            and _contains(item, now_utc)
        ),
        None,
    )
    if reserved is not None:
        return DockLiveStatus(
            state=DockLiveState.RESERVED,
            current_number=reserved.number,
            next_number=next_number,
            minutes_in_operation=None,
        )

    return DockLiveStatus(
        state=DockLiveState.FREE,
        current_number=None,
        next_number=next_number,
        minutes_in_operation=None,
    )
