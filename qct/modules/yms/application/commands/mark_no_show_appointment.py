"""Marca no-show (confirmed → no_show)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qct.modules.yms.application.commands.request_appointment import require_active_site
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.reasons import require_valid_reason
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.application.staff_write import load_for_staff_write
from qct.modules.yms.domain.history import ActorKind
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class MarkNoShowAppointment:
    number: str
    reason_code: str
    comment: str | None
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime


class MarkNoShowAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: MarkNoShowAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _history = load_for_staff_write(
                self._repository,
                number=command.number,
                scope=command.scope,
                features=command.features,
                feature_key="mark_no_show",
                expected_version=command.expected_version,
                forbidden_client="clients cannot mark no-show",
                forbidden_feature="mark_no_show write required",
                action_label="mark no-show",
            )
            reason = require_valid_reason(
                self._catalog,
                action="mark_no_show",
                reason_code=command.reason_code,
                comment=command.comment,
            )
            site = require_active_site(self._catalog, appointment.site_id)
            updated, change = appointment.mark_no_show(
                reason_code=reason,
                comment=command.comment,
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
                no_show_after_minutes=site.no_show_after_minutes,
            )
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
            )
