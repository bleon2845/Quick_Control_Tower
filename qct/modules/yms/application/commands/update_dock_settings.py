"""Actualiza un muelle en la configuración del sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.dto import DockRow
from qct.modules.yms.application.ports import CatalogReadModel, SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.config_impact import appointments_on_dock
from qct.modules.yms.domain.dock import DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    ActiveAppointmentsConflict,
    DockNotFound,
    InvalidConfig,
    OutOfServiceNoteRequired,
)
from qct.shared.ports import UnitOfWork


def _serves_inbound(direction: DockDirection) -> bool:
    return direction in (DockDirection.INBOUND, DockDirection.BOTH)


@dataclass(frozen=True, slots=True)
class UpdateDock:
    site_id: int
    dock_id: int
    name: str
    kind: DockKind
    direction: DockDirection
    sort_order: int
    is_active: bool
    out_of_service_note: str | None
    expected_updated_at: datetime
    confirm: bool
    actor_user_id: int
    scope: ClientScope
    now: datetime


class UpdateDockHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        settings: SiteSettingsRepository,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._settings = settings

    def __call__(self, command: UpdateDock) -> tuple[DockRow, datetime]:
        require_company(command.scope, action="update dock")
        name = command.name.strip()
        if not name:
            raise InvalidConfig("name is required")
        note = (command.out_of_service_note or "").strip() or None
        if not command.is_active and not note:
            raise OutOfServiceNoteRequired(
                "out_of_service_note is required when deactivating a dock"
            )
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            current = next(
                (row for row in self._catalog.docks(site.id) if row.id == command.dock_id),
                None,
            )
            if current is None:
                raise DockNotFound(f"dock {command.dock_id} not found for site {site.id}")

            loses_inbound = _serves_inbound(current.direction) and not _serves_inbound(
                command.direction
            )
            kind_changed = command.kind is not current.kind
            deactivating = current.is_active and not command.is_active
            if deactivating or loses_inbound or kind_changed:
                active = self._settings.future_active_appointments(site.id, now=now)
                affected = appointments_on_dock(active, command.dock_id)
                if affected and not command.confirm:
                    raise ActiveAppointmentsConflict(affected)

            previous = {
                "id": current.id,
                "code": current.code,
                "name": current.name,
                "kind": current.kind.value,
                "direction": current.direction.value,
                "sort_order": current.sort_order,
                "is_active": current.is_active,
                "out_of_service_note": current.out_of_service_note,
            }
            dock = self._settings.update_dock(
                site.id,
                command.dock_id,
                name=name,
                kind=command.kind,
                direction=command.direction,
                sort_order=command.sort_order,
                is_active=command.is_active,
                out_of_service_note=note if not command.is_active else None,
                actor_ref=actor,
            )
            self._settings.log_change(
                site.id,
                section="docks",
                previous_value=previous,
                new_value={
                    "id": dock.id,
                    "code": dock.code,
                    "name": dock.name,
                    "kind": dock.kind.value,
                    "direction": dock.direction.value,
                    "sort_order": dock.sort_order,
                    "is_active": dock.is_active,
                    "out_of_service_note": dock.out_of_service_note,
                },
                actor_ref=actor,
                occurred_at=now,
            )
            touched = self._settings.touch_site(site.id, actor_ref=actor)
            if touched.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return dock, touched.updated_at
