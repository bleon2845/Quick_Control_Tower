"""Revierte el último cambio real de estado."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.physical_dock import lock_and_ensure_physically_free
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.reasons import require_valid_reason
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.application.staff_write import load_for_staff_write
from qct.modules.yms.application.suggest_dock import lock_and_ensure_dock
from qct.modules.yms.domain.errors import NothingToRevert
from qct.modules.yms.domain.history import ActorKind, revert_target
from qct.modules.yms.domain.status import AppointmentStatus
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class RevertAppointment:
    number: str
    reason_code: str
    comment: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class RevertAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: RevertAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, history = load_for_staff_write(
                self._repository,
                number=command.number,
                scope=command.scope,
                features=command.features,
                feature_key="revert_status",
                expected_version=command.expected_version,
                forbidden_client="clients cannot revert appointments",
                forbidden_feature="revert_status write required",
                action_label="revert appointments",
            )
            reason = require_valid_reason(
                self._catalog,
                action="revert",
                reason_code=command.reason_code,
                comment=command.comment,
            )
            target_change = revert_target(appointment.status, history)
            if target_change is None or target_change.from_status is None:
                raise NothingToRevert("nothing to revert")
            target = target_change.from_status

            if appointment.status in (
                AppointmentStatus.CANCELLED,
                AppointmentStatus.REJECTED,
                AppointmentStatus.NO_SHOW,
            ) and target in (
                AppointmentStatus.REQUESTED,
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.ARRIVED,
            ):
                dock_id = appointment.dock_id or appointment.suggested_dock_id
                if dock_id is not None:
                    lock_and_ensure_dock(
                        self._repository,
                        site_id=appointment.site_id,
                        dock_id=dock_id,
                        slot=appointment.slot,
                        direction=appointment.direction,
                        ignore_number=appointment.number,
                    )

            if (
                appointment.status is AppointmentStatus.COMPLETED
                and target is AppointmentStatus.AT_DOCK
                and appointment.dock_id is not None
            ):
                lock_and_ensure_physically_free(
                    self._repository,
                    site_id=appointment.site_id,
                    dock_id=appointment.dock_id,
                    ignore_number=appointment.number,
                )

            updated, change = appointment.revert(
                history,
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
