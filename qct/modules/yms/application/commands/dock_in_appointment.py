"""Envía la cita al muelle (arrived → at_dock)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.physical_dock import lock_and_ensure_physically_free
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.application.staff_write import load_for_staff_write
from qct.modules.yms.domain.errors import DockNotAvailable, DockNotFound
from qct.modules.yms.domain.history import ActorKind
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class DockInAppointment:
    number: str
    dock_id: int
    comment: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class DockInAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: DockInAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = load_for_staff_write(
                self._repository,
                number=command.number,
                scope=command.scope,
                features=command.features,
                feature_key="dock_in",
                expected_version=command.expected_version,
                forbidden_client="clients cannot dock in appointments",
                forbidden_feature="dock_in write required",
                action_label="dock in appointments",
            )
            try:
                dock = lock_and_ensure_physically_free(
                    self._repository,
                    site_id=appointment.site_id,
                    dock_id=command.dock_id,
                    ignore_number=appointment.number,
                )
            except DockNotAvailable as exc:
                if exc.busy_with is not None:
                    raise
                raise DockNotFound(
                    f"dock {command.dock_id} not found for site {appointment.site_id}"
                ) from exc

            updated, change = appointment.dock_in(
                dock=dock,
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
