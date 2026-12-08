"""Choques de muelle entre citas activas."""

from __future__ import annotations

from dataclasses import dataclass

from qct.modules.yms.domain.errors import DockNotAvailable
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import ACTIVE_STATUSES, AppointmentStatus


@dataclass(frozen=True, slots=True)
class BookedSlot:
    dock_id: int
    slot: Slot
    status: AppointmentStatus
    appointment_number: str | None = None


def find_conflicts(
    dock_id: int,
    candidate: Slot,
    booked: tuple[BookedSlot, ...],
    *,
    ignore_number: str | None = None,
) -> tuple[BookedSlot, ...]:
    """Citas activas en el mismo muelle que se solapan con el candidato."""
    hits: list[BookedSlot] = []
    for item in booked:
        if item.dock_id != dock_id:
            continue
        if item.status not in ACTIVE_STATUSES:
            continue
        if ignore_number is not None and item.appointment_number == ignore_number:
            continue
        if item.slot.overlaps(candidate):
            hits.append(item)
    return tuple(hits)


def ensure_dock_free(
    dock_id: int,
    candidate: Slot,
    booked: tuple[BookedSlot, ...],
    *,
    ignore_number: str | None = None,
) -> None:
    conflicts = find_conflicts(
        dock_id, candidate, booked, ignore_number=ignore_number
    )
    if conflicts:
        busy_with = conflicts[0].appointment_number
        raise DockNotAvailable(
            f"dock {dock_id} is busy with {busy_with or 'another appointment'}",
            busy_with=busy_with,
        )
