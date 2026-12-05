"""Actualiza conductor y placa en requested/confirmed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.actions import UPDATE_DRIVER_FEATURE, feature_allows_write
from qct.modules.yms.application.dto import CreateAppointmentResult
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, YmsForbidden
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    InvalidTransition,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.status import AppointmentStatus
from qct.shared.ports import UnitOfWork

_EDITABLE = frozenset({AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED})


@dataclass(frozen=True, slots=True)
class UpdateDriver:
    number: str
    driver_name: str | None
    driver_phone: str | None
    plate: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class UpdateDriverHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: UpdateDriver) -> CreateAppointmentResult:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = self._repository.get(
                command.number, for_update=True
            )
            if command.scope.is_client:
                # Ownership before feature so another client's appointment stays 404.
                if command.scope.client_id != appointment.client_id:
                    raise AppointmentNotFound(
                        f"appointment {command.number} not found"
                    )
                if not feature_allows_write(command.features, UPDATE_DRIVER_FEATURE):
                    raise YmsForbidden("update_driver write required")
                if appointment.status not in _EDITABLE:
                    raise InvalidTransition(
                        f"driver can only be updated in requested or confirmed "
                        f"(got {appointment.status.value})"
                    )
            else:
                if appointment.status not in _EDITABLE:
                    raise InvalidTransition(
                        f"driver can only be updated in requested or confirmed "
                        f"(got {appointment.status.value})"
                    )
                if not feature_allows_write(command.features, UPDATE_DRIVER_FEATURE):
                    raise YmsForbidden("update_driver write required")

            if command.expected_version != appointment.version:
                raise VersionConflict(
                    f"appointment {appointment.number} version conflict "
                    f"(expected {command.expected_version})"
                )

            updated, change = appointment.modify(
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
                driver_name=command.driver_name,
                driver_phone=command.driver_phone,
                plate=command.plate,
                comment="driver/plate updated",
            )
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
            )
            site = None
            for row in self._catalog.sites(active_only=False):
                if row.id == updated.site_id:
                    site = row
                    break
            if site is None:
                raise YmsError(f"site {updated.site_id} not found")
            return CreateAppointmentResult(
                number=updated.number,
                status=updated.status,
                start_at=updated.slot.start_utc,
                end_at=updated.slot.end_utc,
                site_id=updated.site_id,
                client_id=updated.client_id,
                suggested_dock_id=updated.suggested_dock_id,
                version=updated.version,
                site_timezone=site.timezone,
            )
