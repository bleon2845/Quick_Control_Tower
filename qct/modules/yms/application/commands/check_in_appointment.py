"""Registra la llegada (confirmed → arrived)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.commands.request_appointment import require_active_site
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.application.staff_write import load_for_staff_write
from qct.modules.yms.domain.history import ActorKind
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class CheckInAppointment:
    number: str
    observed_plate: str | None
    comment: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class CheckInAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: CheckInAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = load_for_staff_write(
                self._repository,
                number=command.number,
                scope=command.scope,
                features=command.features,
                feature_key="check_in",
                expected_version=command.expected_version,
                forbidden_client="clients cannot check in appointments",
                forbidden_feature="check_in write required",
                action_label="check in appointments",
            )
            site = require_active_site(self._catalog, appointment.site_id)
            plate = (command.observed_plate or "").strip() or None
            updated, change = appointment.check_in(
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
                late_tolerance_minutes=site.late_tolerance_minutes,
                captured_plate=plate,
                plate_confidence=None,
                comment=command.comment,
            )
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
            )
