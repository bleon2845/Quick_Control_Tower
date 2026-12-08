"""Reprograma una cita (solo personal)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.actions import feature_allows_write
from qct.modules.yms.application.commands.request_appointment import require_active_site
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.reasons import require_valid_reason
from qct.modules.yms.application.scope import ClientScope, YmsForbidden, require_company
from qct.modules.yms.application.slot_validation import build_validated_slot
from qct.modules.yms.application.suggest_dock import (
    lock_and_ensure_dock,
    resolve_reschedule_dock,
)
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.status import AppointmentStatus
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class RescheduleAppointment:
    number: str
    start_at: datetime
    duration_minutes: int
    reason_code: str
    comment: str | None
    suggested_dock_id: int | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class RescheduleAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: RescheduleAppointment) -> None:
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
                raise YmsForbidden("clients cannot reschedule appointments")
            require_company(command.scope, action="reschedule appointments")
            if not feature_allows_write(command.features, "reschedule"):
                raise YmsForbidden("reschedule write required")
            if command.expected_version != appointment.version:
                raise VersionConflict(
                    f"appointment {appointment.number} version conflict "
                    f"(expected {command.expected_version})"
                )

            reason = require_valid_reason(
                self._catalog,
                action="reschedule",
                reason_code=command.reason_code,
                comment=command.comment,
            )
            site = require_active_site(self._catalog, appointment.site_id)
            new_slot = build_validated_slot(
                catalog=self._catalog,
                site=site,
                start_at=command.start_at,
                duration_minutes=command.duration_minutes,
                now=now,
            )

            if appointment.status is AppointmentStatus.REQUESTED:
                next_suggested = resolve_reschedule_dock(
                    self._repository,
                    self._catalog,
                    site_id=appointment.site_id,
                    slot=new_slot,
                    direction=appointment.direction,
                    current_suggested_dock_id=appointment.suggested_dock_id,
                    requested_dock_id=command.suggested_dock_id,
                    ignore_number=appointment.number,
                )
            elif appointment.status is AppointmentStatus.CONFIRMED:
                dock_id = (
                    command.suggested_dock_id
                    if command.suggested_dock_id is not None
                    else appointment.suggested_dock_id
                )
                if dock_id is None:
                    raise YmsError("confirmed appointment requires a suggested dock")
                next_suggested = lock_and_ensure_dock(
                    self._repository,
                    site_id=appointment.site_id,
                    dock_id=dock_id,
                    slot=new_slot,
                    direction=appointment.direction,
                    ignore_number=appointment.number,
                )
            else:
                # InvalidTransition lo lanza appointment.reschedule vía next_status.
                next_suggested = command.suggested_dock_id

            updated, change, schedule = appointment.reschedule(
                new_slot=new_slot,
                reason_code=reason,
                comment=command.comment,
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
                suggested_dock_id=next_suggested,
            )
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
                schedule_change=schedule,
            )
