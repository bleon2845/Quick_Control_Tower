"""Aprueba una solicitud y asigna el muelle sugerido."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.actions import feature_allows_write
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, YmsForbidden, require_company
from qct.modules.yms.domain.conflicts import ensure_dock_free
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    DockNotAvailable,
    DockNotFound,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.history import ActorKind
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class ApproveAppointment:
    number: str
    suggested_dock_id: int
    comment: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class ApproveAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: ApproveAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = self._repository.get(
                command.number, for_update=True
            )
            if command.scope.is_client:
                if command.scope.client_id != appointment.client_id:
                    raise AppointmentNotFound(
                        f"appointment {command.number} not found"
                    )
                raise YmsForbidden("clients cannot approve appointments")
            require_company(command.scope, action="approve appointments")
            if not feature_allows_write(command.features, "approve"):
                raise YmsForbidden("approve write required")
            if command.expected_version != appointment.version:
                raise VersionConflict(
                    f"appointment {appointment.number} version conflict "
                    f"(expected {command.expected_version})"
                )

            try:
                dock = self._repository.lock_dock(
                    appointment.site_id, command.suggested_dock_id
                )
            except DockNotAvailable as exc:
                # lock_dock marca ausente como DockNotAvailable; approve exige 404.
                raise DockNotFound(
                    f"dock {command.suggested_dock_id} not found for site "
                    f"{appointment.site_id}"
                ) from exc

            if not dock.can_serve(appointment.direction):
                # Inactivo o dirección incompatible → 422 (YmsError).
                raise YmsError(
                    f"dock {dock.code} cannot serve {appointment.direction.value} "
                    f"(inactive or wrong direction)"
                )

            booked = self._repository.booked_slots_for_docks(
                (dock.id,), appointment.slot
            )
            ensure_dock_free(
                dock.id,
                appointment.slot,
                booked,
                ignore_number=appointment.number,
            )

            updated, change = appointment.confirm(
                suggested_dock_id=dock.id,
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
