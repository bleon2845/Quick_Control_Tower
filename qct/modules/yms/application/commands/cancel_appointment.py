"""Cancela una solicitud/cita respetando scope y feature por acción."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.actions import feature_allows_write
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.reasons import require_valid_reason
from qct.modules.yms.application.scope import ClientScope, YmsForbidden, require_company
from qct.modules.yms.domain.errors import AppointmentNotFound, InvalidTransition, VersionConflict
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.status import AppointmentStatus
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class CancelAppointment:
    number: str
    expected_version: int
    reason_code: str
    comment: str | None
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class CancelAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: CancelAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = self._repository.get(command.number, for_update=True)
            if command.scope.is_client:
                # Ownership before feature so another client's appointment stays 404.
                if command.scope.client_id != appointment.client_id:
                    raise AppointmentNotFound(f"appointment {command.number} not found")
                if not feature_allows_write(command.features, "cancel"):
                    raise YmsForbidden("cancel write required")
                if appointment.status is not AppointmentStatus.REQUESTED:
                    raise InvalidTransition(
                        f"clients can only cancel requested appointments (got {appointment.status.value})"
                    )
            else:
                if not feature_allows_write(command.features, "cancel"):
                    raise YmsForbidden("cancel write required")
                require_company(command.scope, action="cancel appointments")
            if command.expected_version != appointment.version:
                raise VersionConflict(
                    f"appointment {appointment.number} version conflict "
                    f"(expected {command.expected_version})"
                )
            reason = require_valid_reason(
                self._catalog,
                action="cancel",
                reason_code=command.reason_code,
                comment=command.comment,
            )
            updated, change = appointment.cancel(
                reason_code=reason,
                comment=command.comment,
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
            )
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
            )
