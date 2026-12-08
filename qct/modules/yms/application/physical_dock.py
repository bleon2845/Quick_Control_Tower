"""Ocupación física de un muelle (una cita at_dock a la vez)."""

from __future__ import annotations

from qct.modules.yms.application.ports import AppointmentRepository
from qct.modules.yms.domain.dock import Dock
from qct.modules.yms.domain.errors import DockNotAvailable


def lock_and_ensure_physically_free(
    repository: AppointmentRepository,
    *,
    site_id: int,
    dock_id: int,
    ignore_number: str | None = None,
) -> Dock:
    """Bloquea el muelle y exige que no haya otra cita at_dock."""
    dock = repository.lock_dock(site_id, dock_id)
    busy = repository.at_dock_number(dock.id)
    if busy is not None and busy != ignore_number:
        raise DockNotAvailable(
            f"dock {dock.id} is occupied by {busy}",
            busy_with=busy,
        )
    return dock
