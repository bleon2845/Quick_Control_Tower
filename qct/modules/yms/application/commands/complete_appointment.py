"""Cierra el muelle (at_dock → completed)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.application.staff_write import load_for_staff_write
from qct.modules.yms.domain.history import ActorKind
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class CompleteAppointment:
    number: str
    comment: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class CompleteAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: CompleteAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = load_for_staff_write(
                self._repository,
                number=command.number,
                scope=command.scope,
                features=command.features,
                feature_key="complete",
                expected_version=command.expected_version,
                forbidden_client="clients cannot complete appointments",
                forbidden_feature="complete write required",
                action_label="complete appointments",
            )
            updated, change = appointment.complete(
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
                comment=command.comment,
            )
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
            )
