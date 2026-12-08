"""Detalle de una cita con acciones permitidas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from qct.modules.yms.application.actions import feature_allows_write, filter_allowed_actions
from qct.modules.yms.application.dto import AppointmentDetailResult
from qct.modules.yms.application.ports import AppointmentReadModel, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, redact_detail
from qct.modules.yms.domain.appointment import (
    LATE_TOLERANCE_MINUTES,
    NO_SHOW_AFTER_MINUTES,
)
from qct.modules.yms.domain.errors import AppointmentNotFound
from qct.modules.yms.domain.history import revert_target, state_durations
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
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

            site = self._catalog.site_by_id(detail.site_id)
            site_timezone = site.timezone if site is not None else "America/New_York"
            late_tolerance = (
                site.late_tolerance_minutes
                if site is not None
                else LATE_TOLERANCE_MINUTES
            )
            no_show_after = (
                site.no_show_after_minutes
                if site is not None
                else NO_SHOW_AFTER_MINUTES
            )

            if query.scope.hide_docks:
                detail = redact_detail(detail)

            durations = state_durations(detail.status_history, now)
            target = revert_target(detail.status, detail.status_history)
            revert_to = (
                None
                if target is None or target.from_status is None
                else target.from_status.value
            )

            if query.scope.is_client:
                if (
                    detail.status is AppointmentStatus.REQUESTED
                    and feature_allows_write(query.features, "cancel")
                ):
                    actions: tuple[str, ...] = (AppointmentAction.CANCEL.value,)
                else:
                    actions = ()
                revert_to = None
            else:
                actions = filter_allowed_actions(
                    detail.status, detail.status_history, query.features
                )
                mark = AppointmentAction.MARK_NO_SHOW.value
                if mark in actions:
                    earliest = detail.start_at + timedelta(minutes=no_show_after)
                    if now < earliest:
                        actions = tuple(action for action in actions if action != mark)

            return AppointmentDetailResult(
                detail=detail,
                state_durations=durations,
                allowed_actions=actions,
                site_timezone=site_timezone,
                site_late_tolerance_minutes=late_tolerance,
                site_no_show_after_minutes=no_show_after,
                revert_to=revert_to,
            )
