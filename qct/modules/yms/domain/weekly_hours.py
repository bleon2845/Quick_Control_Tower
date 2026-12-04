"""Validación del horario semanal del sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from qct.modules.yms.domain.errors import InvalidConfig
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.slot import SLOT_STEP_MINUTES


@dataclass(frozen=True, slots=True)
class WeekdayHoursDraft:
    weekday: int
    is_working: bool
    opens_at: time | None
    closes_at: time | None


def _aligned_time(value: time) -> bool:
    return (
        value.minute % SLOT_STEP_MINUTES == 0
        and value.second == 0
        and value.microsecond == 0
    )


def validate_weekly_hours(
    drafts: tuple[WeekdayHoursDraft, ...],
) -> tuple[OperatingWindow, ...]:
    """Valida y convierte borradores a ventanas. Solo días laborables."""
    by_day = {draft.weekday: draft for draft in drafts}
    if set(by_day) != set(range(7)) or len(drafts) != 7:
        raise InvalidConfig("weekly hours must include weekdays 0..6 once each")

    windows: list[OperatingWindow] = []
    for weekday in range(7):
        draft = by_day[weekday]
        if not draft.is_working:
            continue
        if draft.opens_at is None or draft.closes_at is None:
            raise InvalidConfig(
                f"weekday {weekday} is working but missing opens_at/closes_at"
            )
        if not _aligned_time(draft.opens_at) or not _aligned_time(draft.closes_at):
            raise InvalidConfig(
                f"weekday {weekday} hours must align to {SLOT_STEP_MINUTES} minutes"
            )
        if draft.opens_at >= draft.closes_at:
            raise InvalidConfig(
                f"weekday {weekday} opens_at must be before closes_at"
            )
        windows.append(
            OperatingWindow(weekday, draft.opens_at, draft.closes_at)
        )
    return tuple(windows)
