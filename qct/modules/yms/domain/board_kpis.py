"""KPI de la agenda de muelles."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence

from qct.modules.yms.domain.status import AppointmentStatus


@dataclass(frozen=True, slots=True)
class BoardAppointmentKpiInput:
    status: AppointmentStatus
    end_utc: datetime
    arrived_late: bool


@dataclass(frozen=True, slots=True)
class BoardKpis:
    appointments_today: int
    pending_requests: int
    at_dock_now: int
    completed_today: int
    late_count: int
    over_time_count: int


def board_kpis(
    appointments: Sequence[BoardAppointmentKpiInput],
    now: datetime,
) -> BoardKpis:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now_utc = now.astimezone(timezone.utc)

    pending = 0
    at_dock = 0
    completed = 0
    late = 0
    over_time = 0
    for item in appointments:
        if item.status is AppointmentStatus.REQUESTED:
            pending += 1
        if item.status is AppointmentStatus.AT_DOCK:
            at_dock += 1
            if now_utc > item.end_utc:
                over_time += 1
        if item.status is AppointmentStatus.COMPLETED:
            completed += 1
        if item.arrived_late:
            late += 1

    return BoardKpis(
        appointments_today=len(appointments),
        pending_requests=pending,
        at_dock_now=at_dock,
        completed_today=completed,
        late_count=late,
        over_time_count=over_time,
    )
