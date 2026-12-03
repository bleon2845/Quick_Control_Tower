"""Ventana de muelle: pasos de 15 minutos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.errors import InvalidSlot
from qct.modules.yms.domain.site_time import to_utc

SLOT_STEP_MINUTES = 15
VIEW_GRANULARITIES: tuple[int, ...] = (15, 30, 60)


def _assert_utc_aware(moment: datetime, label: str) -> None:
    if moment.tzinfo is None:
        raise InvalidSlot(f"{label} must be timezone-aware UTC")
    if moment.utcoffset() != timedelta(0):
        raise InvalidSlot(f"{label} must be UTC")


def _aligned(moment: datetime) -> bool:
    return (
        moment.minute % SLOT_STEP_MINUTES == 0
        and moment.second == 0
        and moment.microsecond == 0
    )


@dataclass(frozen=True, slots=True)
class Slot:
    start_utc: datetime
    end_utc: datetime

    def __post_init__(self) -> None:
        _assert_utc_aware(self.start_utc, "start_utc")
        _assert_utc_aware(self.end_utc, "end_utc")
        if self.end_utc <= self.start_utc:
            raise InvalidSlot("end_utc must be after start_utc")
        if not _aligned(self.start_utc) or not _aligned(self.end_utc):
            raise InvalidSlot("slot boundaries must align to 15-minute steps")
        minutes = int((self.end_utc - self.start_utc).total_seconds() // 60)
        if minutes < SLOT_STEP_MINUTES or minutes % SLOT_STEP_MINUTES != 0:
            raise InvalidSlot(
                f"duration must be a positive multiple of {SLOT_STEP_MINUTES} minutes"
            )

    @property
    def duration_minutes(self) -> int:
        return int((self.end_utc - self.start_utc).total_seconds() // 60)

    def overlaps(self, other: Slot) -> bool:
        """Los extremos que se tocan no chocan."""
        return self.start_utc < other.end_utc and other.start_utc < self.end_utc

    @classmethod
    def from_local(
        cls,
        start_local: datetime,
        duration_minutes: int,
        tz: ZoneInfo,
    ) -> Slot:
        """Construye un slot desde hora local ingenua y duración en minutos."""
        if duration_minutes < SLOT_STEP_MINUTES or duration_minutes % SLOT_STEP_MINUTES != 0:
            raise InvalidSlot(
                f"duration must be a positive multiple of {SLOT_STEP_MINUTES} minutes"
            )
        if start_local.tzinfo is not None:
            raise InvalidSlot("start_local must be naive")
        if (
            start_local.minute % SLOT_STEP_MINUTES != 0
            or start_local.second != 0
            or start_local.microsecond != 0
        ):
            raise InvalidSlot("start_local must align to 15-minute steps")
        start_utc = to_utc(start_local, tz)
        end_utc = start_utc + timedelta(minutes=duration_minutes)
        # Normaliza a UTC aware con tzinfo timezone.utc
        start_utc = start_utc.astimezone(timezone.utc)
        end_utc = end_utc.astimezone(timezone.utc)
        return cls(start_utc=start_utc, end_utc=end_utc)
