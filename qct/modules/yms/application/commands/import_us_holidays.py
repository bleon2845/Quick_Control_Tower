"""Importa festivos federales USA seleccionados como cierres."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.ports import SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.config_impact import appointments_on_local_day
from qct.modules.yms.domain.errors import ActiveAppointmentsConflict, InvalidConfig
from qct.modules.yms.domain.site_time import to_local
from qct.modules.yms.domain.us_holidays import us_federal_holidays
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class ImportUsHolidays:
    site_id: int
    year: int
    dates: tuple[date, ...]
    expected_updated_at: datetime
    confirm: bool
    actor_user_id: int
    scope: ClientScope
    now: datetime


class ImportUsHolidaysHandler:
    def __init__(self, uow: UnitOfWork, settings: SiteSettingsRepository) -> None:
        self._uow = uow
        self._settings = settings

    def __call__(self, command: ImportUsHolidays) -> tuple[int, datetime]:
        require_company(command.scope, action="import US holidays")
        if command.year < 2000 or command.year > 2100:
            raise InvalidConfig("year out of range")
        catalog = {item.observed_on: item.name for item in us_federal_holidays(command.year)}
        selected = []
        for day in command.dates:
            name = catalog.get(day)
            if name is None:
                raise InvalidConfig(
                    f"{day.isoformat()} is not a US federal holiday in {command.year}"
                )
            selected.append((day, name))
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            today = to_local(now, ZoneInfo(site.timezone)).date()
            for day, _name in selected:
                if day < today:
                    raise InvalidConfig("closed_on must not be in the past")

            active = self._settings.future_active_appointments(site.id, now=now)
            tz = ZoneInfo(site.timezone)
            affected: list[str] = []
            seen: set[str] = set()
            for day, _name in selected:
                for number in appointments_on_local_day(active, day, tz):
                    if number not in seen:
                        seen.add(number)
                        affected.append(number)
            if affected and not command.confirm:
                raise ActiveAppointmentsConflict(tuple(affected))

            inserted = self._settings.add_closures_bulk(
                site.id,
                tuple(selected),
                source="us_holiday",
                actor_ref=actor,
            )
            self._settings.log_change(
                site.id,
                section="closures",
                previous_value={},
                new_value={
                    "action": "import_us_holidays",
                    "year": command.year,
                    "dates": [day.isoformat() for day, _ in selected],
                    "inserted": inserted,
                },
                actor_ref=actor,
                occurred_at=now,
            )
            touched = self._settings.touch_site(site.id, actor_ref=actor)
            if touched.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return inserted, touched.updated_at
