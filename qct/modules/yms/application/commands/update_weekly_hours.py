"""Reemplaza el horario semanal de un sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.ports import CatalogReadModel, SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.config_impact import appointments_outside_weekly_hours
from qct.modules.yms.domain.errors import ActiveAppointmentsConflict, InvalidConfig
from qct.modules.yms.domain.weekly_hours import WeekdayHoursDraft, validate_weekly_hours
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class UpdateWeeklyHours:
    site_id: int
    drafts: tuple[WeekdayHoursDraft, ...]
    expected_updated_at: datetime
    confirm: bool
    actor_user_id: int
    scope: ClientScope
    now: datetime


class UpdateWeeklyHoursHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        settings: SiteSettingsRepository,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._settings = settings

    def __call__(self, command: UpdateWeeklyHours) -> datetime:
        require_company(command.scope, action="update weekly hours")
        windows = validate_weekly_hours(command.drafts)
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            previous = [
                {
                    "weekday": row.weekday,
                    "opens_at": row.opens_at.isoformat(timespec="minutes"),
                    "closes_at": row.closes_at.isoformat(timespec="minutes"),
                }
                for row in self._catalog.operating_windows(site.id)
            ]
            active = self._settings.future_active_appointments(site.id, now=now)
            affected = appointments_outside_weekly_hours(
                active, windows, ZoneInfo(site.timezone)
            )
            if affected and not command.confirm:
                raise ActiveAppointmentsConflict(affected)

            self._settings.replace_operating_windows(
                site.id, windows, actor_ref=actor
            )
            new_value = [
                {
                    "weekday": window.weekday,
                    "opens_at": window.opens_at.isoformat(timespec="minutes"),
                    "closes_at": window.closes_at.isoformat(timespec="minutes"),
                }
                for window in windows
            ]
            self._settings.log_change(
                site.id,
                section="weekly_hours",
                previous_value={"windows": previous},
                new_value={"windows": new_value},
                actor_ref=actor,
                occurred_at=now,
            )
            touched = self._settings.touch_site(site.id, actor_ref=actor)
            if touched.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return touched.updated_at
