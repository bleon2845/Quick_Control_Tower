"""Ventanas de operación del sitio (sin turnos que crucen medianoche)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.errors import OutsideOperatingWindow
from qct.modules.yms.domain.site_time import to_local
from qct.modules.yms.domain.slot import Slot


@dataclass(frozen=True, slots=True)
class OperatingWindow:
    weekday: int  # 0 = Monday … 6 = Sunday
    opens_at: time
    closes_at: time

    def __post_init__(self) -> None:
        if not 0 <= self.weekday <= 6:
            raise ValueError("weekday must be 0..6")
        if self.opens_at >= self.closes_at:
            raise ValueError("opens_at must be before closes_at")


def ensure_within_windows(
    slot: Slot,
    windows: tuple[OperatingWindow, ...],
    tz: ZoneInfo,
) -> None:
    """Exige que todo el slot caiga en la ventana del mismo día local."""
    start_local = to_local(slot.start_utc, tz)
    end_local = to_local(slot.end_utc, tz)
    if start_local.date() != end_local.date():
        raise OutsideOperatingWindow("slot must stay within a single local day")
    weekday = start_local.weekday()
    match = next((window for window in windows if window.weekday == weekday), None)
    if match is None:
        raise OutsideOperatingWindow(f"site is closed on weekday {weekday}")
    start_t = start_local.timetz().replace(tzinfo=None)
    end_t = end_local.timetz().replace(tzinfo=None)
    if start_t < match.opens_at or end_t > match.closes_at:
        raise OutsideOperatingWindow(
            f"slot {start_t.isoformat()}–{end_t.isoformat()} outside "
            f"{match.opens_at.isoformat()}–{match.closes_at.isoformat()}"
        )
