"""Actualiza tolerancias late / no-show del sitio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.ports import SiteSettingsRepository
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.duration import validate_site_duration_config
from qct.modules.yms.domain.errors import InvalidConfig
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class UpdateSiteTolerances:
    site_id: int
    late_tolerance_minutes: int
    no_show_after_minutes: int
    min_appointment_minutes: int
    duration_step_minutes: int
    expected_updated_at: datetime
    actor_user_id: int
    scope: ClientScope
    now: datetime


class UpdateSiteTolerancesHandler:
    def __init__(self, uow: UnitOfWork, settings: SiteSettingsRepository) -> None:
        self._uow = uow
        self._settings = settings

    def __call__(self, command: UpdateSiteTolerances) -> datetime:
        require_company(command.scope, action="update site tolerances")
        if command.late_tolerance_minutes < 0 or command.no_show_after_minutes < 0:
            raise InvalidConfig("tolerances must be >= 0")
        validate_site_duration_config(
            command.min_appointment_minutes, command.duration_step_minutes
        )
        now = command.now.astimezone(timezone.utc)
        actor = str(command.actor_user_id)
        with self._uow:
            site = self._settings.assert_site_version(
                command.site_id, command.expected_updated_at
            )
            previous = {
                "late_tolerance_minutes": site.late_tolerance_minutes,
                "no_show_after_minutes": site.no_show_after_minutes,
                "min_appointment_minutes": site.min_appointment_minutes,
                "duration_step_minutes": site.duration_step_minutes,
            }
            updated = self._settings.update_tolerances(
                site.id,
                late_tolerance_minutes=command.late_tolerance_minutes,
                no_show_after_minutes=command.no_show_after_minutes,
                min_appointment_minutes=command.min_appointment_minutes,
                duration_step_minutes=command.duration_step_minutes,
                actor_ref=actor,
            )
            self._settings.log_change(
                site.id,
                section="tolerances",
                previous_value=previous,
                new_value={
                    "late_tolerance_minutes": command.late_tolerance_minutes,
                    "no_show_after_minutes": command.no_show_after_minutes,
                    "min_appointment_minutes": command.min_appointment_minutes,
                    "duration_step_minutes": command.duration_step_minutes,
                },
                actor_ref=actor,
                occurred_at=now,
            )
            if updated.updated_at is None:
                raise InvalidConfig("site.updated_at missing after save")
            return updated.updated_at
