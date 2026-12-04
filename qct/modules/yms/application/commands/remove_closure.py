"""Quita un cierre del sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.ports import SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.errors import InvalidConfig
from qct.modules.yms.domain.site_time import to_local
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class RemoveClosure:
    site_id: int
    closure_id: int
    expected_updated_at: datetime
    actor_user_id: int
    scope: ClientScope
    now: datetime


class RemoveClosureHandler:
    def __init__(self, uow: UnitOfWork, settings: SiteSettingsRepository) -> None:
        self._uow = uow
        self._settings = settings

    def __call__(self, command: RemoveClosure) -> datetime:
        require_company(command.scope, action="remove site closure")
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            removed = self._settings.remove_closure(site.id, command.closure_id)
            today = to_local(now, ZoneInfo(site.timezone)).date()
            if removed.closed_on < today:
                raise InvalidConfig("closed_on must not be in the past")
            self._settings.log_change(
                site.id,
                section="closures",
                previous_value={
                    "closed_on": removed.closed_on.isoformat(),
                    "reason": removed.reason,
                    "source": removed.source,
                },
                new_value={"action": "remove"},
                actor_ref=actor,
                occurred_at=now,
            )
            touched = self._settings.touch_site(site.id, actor_ref=actor)
            if touched.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return touched.updated_at
