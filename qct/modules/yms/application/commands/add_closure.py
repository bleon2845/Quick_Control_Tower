"""Agrega un cierre manual al sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import SiteClosureRow
from qct.modules.yms.application.ports import SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.config_impact import appointments_on_local_day
from qct.modules.yms.domain.errors import ActiveAppointmentsConflict, InvalidConfig
from qct.modules.yms.domain.site_time import to_local
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class AddClosure:
    site_id: int
    closed_on: date
    reason: str
    expected_updated_at: datetime
    confirm: bool
    actor_user_id: int
    scope: ClientScope
    now: datetime


class AddClosureHandler:
    def __init__(self, uow: UnitOfWork, settings: SiteSettingsRepository) -> None:
        self._uow = uow
        self._settings = settings

    def __call__(self, command: AddClosure) -> tuple[SiteClosureRow, datetime]:
        require_company(command.scope, action="add site closure")
        reason = command.reason.strip()
        if not reason:
            raise InvalidConfig("reason is required")
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            today = to_local(now, ZoneInfo(site.timezone)).date()
            if command.closed_on < today:
                raise InvalidConfig("closed_on must not be in the past")

            active = self._settings.future_active_appointments(site.id, now=now)
            affected = appointments_on_local_day(
                active, command.closed_on, ZoneInfo(site.timezone)
            )
            if affected and not command.confirm:
                raise ActiveAppointmentsConflict(affected)

            row = self._settings.add_closure(
                site.id,
                closed_on=command.closed_on,
                reason=reason,
                source="manual",
                actor_ref=actor,
            )
            self._settings.log_change(
                site.id,
                section="closures",
                previous_value={},
                new_value={
                    "action": "add",
                    "closed_on": command.closed_on.isoformat(),
                    "reason": reason,
                    "source": "manual",
                },
                actor_ref=actor,
                occurred_at=now,
            )
            touched = self._settings.touch_site(site.id, actor_ref=actor)
            if touched.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return row, touched.updated_at
