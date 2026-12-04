"""Detalle de una cita con acciones permitidas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from qct.modules.yms.application.actions import filter_allowed_actions
from qct.modules.yms.application.dto import AppointmentDetailResult
from qct.modules.yms.application.ports import AppointmentReadModel, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, redact_detail
from qct.modules.yms.domain.errors import AppointmentNotFound
from qct.modules.yms.domain.history import state_durations
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetAppointment:
    number: str
    scope: ClientScope
    features: dict[str, Any]
    now: datetime


class GetAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        appointments: AppointmentReadModel,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._appointments = appointments

    def __call__(self, query: GetAppointment) -> AppointmentDetailResult:
        now = query.now.astimezone(timezone.utc)
        with self._uow:
            client_id = query.scope.client_id if query.scope.is_client else None
            detail = self._appointments.detail(query.number, client_id)
            if detail is None:
                raise AppointmentNotFound(f"appointment {query.number} not found")

            site_timezone = "America/New_York"
            for site in self._catalog.sites(active_only=False):
                if site.id == detail.site_id:
                    site_timezone = site.timezone
                    break

            if query.scope.hide_docks:
                detail = redact_detail(detail)

            durations = state_durations(detail.status_history, now)
            actions = filter_allowed_actions(
                detail.status, detail.status_history, query.features
            )
            return AppointmentDetailResult(
                detail=detail,
                state_durations=durations,
                allowed_actions=actions,
                site_timezone=site_timezone,
            )
