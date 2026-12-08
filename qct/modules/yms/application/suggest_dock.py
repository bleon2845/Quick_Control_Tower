"""Selección de muelle sugerido (solicitud y reprogramación)."""

from __future__ import annotations

from qct.modules.yms.application.dto import DockRow
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.domain.conflicts import ensure_dock_free, find_conflicts
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection, DockKind
from qct.modules.yms.domain.errors import DockNotAvailable, DockNotFound, YmsError
from qct.modules.yms.domain.slot import Slot


def _dock_from_row(row: DockRow) -> Dock:
    return Dock(
        id=row.id,
        site_id=row.site_id,
        code=row.code,
        name=row.name,
        direction=DockDirection(row.direction),
        is_active=row.is_active,
        out_of_service_note=row.out_of_service_note,
        kind=DockKind(row.kind),
    )


def suggestable_docks(
    catalog: CatalogReadModel,
    site_id: int,
    direction: Direction,
) -> tuple[Dock, ...]:
    """Muelles activos kind=dock que atienden la dirección, en orden de catálogo.

    La rampa nunca se sugiere automáticamente.
    """
    result: list[Dock] = []
    for row in catalog.docks(site_id):
        dock = _dock_from_row(row)
        if dock.kind is not DockKind.DOCK:
            continue
        if not dock.is_active:
            continue
        if not dock.can_serve(direction):
            continue
        result.append(dock)
    return tuple(result)


def pick_suggested_dock(
    repository: AppointmentRepository,
    catalog: CatalogReadModel,
    *,
    site_id: int,
    slot: Slot,
    direction: Direction,
    ignore_number: str | None = None,
) -> int:
    """Primer muelle libre del catálogo; si no hay, ``DockNotAvailable`` sin busy_with."""
    for dock in suggestable_docks(catalog, site_id, direction):
        locked = repository.lock_dock(site_id, dock.id)
        booked = repository.booked_slots_for_docks((locked.id,), slot)
        if not find_conflicts(
            locked.id, slot, booked, ignore_number=ignore_number
        ):
            return locked.id
    raise DockNotAvailable("No docks are free at that time.")


def lock_and_ensure_dock(
    repository: AppointmentRepository,
    *,
    site_id: int,
    dock_id: int,
    slot: Slot,
    direction: Direction,
    ignore_number: str | None = None,
) -> int:
    """Valida un muelle explícito: existe, can_serve y libre. Devuelve dock_id."""
    try:
        dock = repository.lock_dock(site_id, dock_id)
    except DockNotAvailable as exc:
        raise DockNotFound(f"dock {dock_id} not found for site {site_id}") from exc
    if not dock.can_serve(direction):
        raise YmsError(
            f"dock {dock.code} cannot serve {direction.value}; choose another dock"
        )
    booked = repository.booked_slots_for_docks((dock.id,), slot)
    ensure_dock_free(dock.id, slot, booked, ignore_number=ignore_number)
    return dock.id


def resolve_reschedule_dock(
    repository: AppointmentRepository,
    catalog: CatalogReadModel,
    *,
    site_id: int,
    slot: Slot,
    direction: Direction,
    current_suggested_dock_id: int | None,
    requested_dock_id: int | None,
    ignore_number: str,
) -> int:
    """Muelle para reprogramar requested/confirmed.

    Si mandan uno, se valida. Si no, se conserva el actual si sigue libre;
    si no, se elige otro automáticamente.
    """
    if requested_dock_id is not None:
        return lock_and_ensure_dock(
            repository,
            site_id=site_id,
            dock_id=requested_dock_id,
            slot=slot,
            direction=direction,
            ignore_number=ignore_number,
        )
    if current_suggested_dock_id is not None:
        try:
            return lock_and_ensure_dock(
                repository,
                site_id=site_id,
                dock_id=current_suggested_dock_id,
                slot=slot,
                direction=direction,
                ignore_number=ignore_number,
            )
        except (DockNotFound, DockNotAvailable, YmsError):
            pass
    return pick_suggested_dock(
        repository,
        catalog,
        site_id=site_id,
        slot=slot,
        direction=direction,
        ignore_number=ignore_number,
    )
