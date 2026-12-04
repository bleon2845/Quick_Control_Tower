"""Crea un muelle en la configuración del sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.dto import DockRow
from qct.modules.yms.application.ports import SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.dock import DockDirection, DockKind
from qct.modules.yms.domain.errors import InvalidConfig
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class CreateDock:
    site_id: int
    code: str
    name: str
    kind: DockKind
    direction: DockDirection
    sort_order: int
    expected_updated_at: datetime
    actor_user_id: int
    scope: ClientScope
    now: datetime


class CreateDockHandler:
    def __init__(self, uow: UnitOfWork, settings: SiteSettingsRepository) -> None:
        self._uow = uow
        self._settings = settings

    def __call__(self, command: CreateDock) -> tuple[DockRow, datetime]:
        require_company(command.scope, action="create dock")
        code = command.code.strip()
        name = command.name.strip()
        if not code or not name:
            raise InvalidConfig("code and name are required")
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            dock = self._settings.create_dock(
                site.id,
                code=code,
                name=name,
                kind=command.kind,
                direction=command.direction,
                sort_order=command.sort_order,
                actor_ref=actor,
            )
            self._settings.log_change(
                site.id,
                section="docks",
                previous_value={},
                new_value={
                    "action": "create",
                    "id": dock.id,
                    "code": dock.code,
                    "name": dock.name,
                    "kind": dock.kind.value,
                    "direction": dock.direction.value,
                    "sort_order": dock.sort_order,
                },
                actor_ref=actor,
                occurred_at=now,
            )
            touched = self._settings.touch_site(site.id, actor_ref=actor)
            if touched.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return dock, touched.updated_at
