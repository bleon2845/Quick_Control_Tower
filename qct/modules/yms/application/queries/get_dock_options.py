"""Opciones de muelle para aprobar, reprogramar o enviar a muelle."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from qct.modules.yms.application.actions import feature_allows_write
from qct.modules.yms.application.dto import DockOptionView, NextReservedView
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, YmsForbidden, require_company
from qct.modules.yms.domain.conflicts import find_conflicts
from qct.modules.yms.domain.dock import Dock, DockDirection, DockKind
from qct.modules.yms.domain.errors import InvalidSlot
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentStatus
from qct.shared.ports import UnitOfWork

DockOptionsPurpose = Literal["schedule", "dock_in"]


@dataclass(frozen=True, slots=True)
class GetDockOptions:
    number: str
    start_at: datetime | None
    duration_minutes: int | None
    scope: ClientScope
    features: dict
    now: datetime
    purpose: DockOptionsPurpose = "schedule"


class GetDockOptionsHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        repository: AppointmentRepository,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._repository = repository

    def __call__(self, query: GetDockOptions) -> tuple[DockOptionView, ...]:
        if query.scope.is_client:
            raise YmsForbidden("clients cannot list dock options")
        require_company(query.scope, action="list dock options")
        if query.purpose == "dock_in":
            if not feature_allows_write(query.features, "dock_in"):
                raise YmsForbidden("dock_in write required")
        elif not (
            feature_allows_write(query.features, "approve")
            or feature_allows_write(query.features, "reschedule")
        ):
            raise YmsForbidden("approve or reschedule write required")

        now = query.now.astimezone(timezone.utc)
        with self._uow:
            appointment, _ = self._repository.get(query.number, for_update=False)
            if query.start_at is None:
                slot = appointment.slot
            else:
                if query.duration_minutes is None:
                    raise InvalidSlot("duration_minutes is required with start_at")
                if query.start_at.tzinfo is None:
                    raise InvalidSlot("start_at must include a timezone")
                start = query.start_at.astimezone(timezone.utc)
                slot = Slot(
                    start_utc=start,
                    end_utc=start + timedelta(minutes=query.duration_minutes),
                )

            remaining_start = max(slot.start_utc, now)
            dock_rows = self._catalog.docks(appointment.site_id)
            dock_ids = tuple(row.id for row in dock_rows)
            booked = self._repository.booked_slots_for_docks(dock_ids, slot)
            remaining_booked = tuple(
                item
                for item in booked
                if item.slot.end_utc > remaining_start
                and item.slot.start_utc < slot.end_utc
            )
            options: list[DockOptionView] = []
            for row in dock_rows:
                dock = Dock(
                    id=row.id,
                    site_id=row.site_id,
                    code=row.code,
                    name=row.name,
                    direction=DockDirection(row.direction),
                    is_active=row.is_active,
                    out_of_service_note=row.out_of_service_note,
                    kind=DockKind(row.kind),
                )
                can_serve = dock.can_serve(appointment.direction)
                if query.purpose == "dock_in":
                    if dock.kind not in (DockKind.DOCK, DockKind.RAMP):
                        continue
                    at_dock = self._repository.at_dock_number(dock.id)
                    if at_dock == appointment.number:
                        at_dock = None
                    available = bool(dock.is_active and can_serve and at_dock is None)
                    busy_with = at_dock
                else:
                    conflicts = find_conflicts(
                        dock.id,
                        slot,
                        booked,
                        ignore_number=appointment.number,
                    )
                    busy_with = (
                        conflicts[0].appointment_number if conflicts else None
                    )
                    available = bool(dock.is_active and can_serve and not conflicts)

                next_reserved = _next_reserved(
                    dock.id,
                    remaining_booked,
                    ignore_number=appointment.number,
                    exclude_at_dock=query.purpose == "dock_in",
                )
                options.append(
                    DockOptionView(
                        dock_id=dock.id,
                        code=dock.code,
                        kind=dock.kind.value,
                        direction=dock.direction.value,
                        is_active=dock.is_active,
                        out_of_service_note=dock.out_of_service_note,
                        can_serve=can_serve,
                        available=available,
                        busy_with=busy_with,
                        next_reserved=next_reserved,
                    )
                )
            return tuple(options)


def _next_reserved(
    dock_id: int,
    booked,
    *,
    ignore_number: str,
    exclude_at_dock: bool,
) -> NextReservedView | None:
    candidates = []
    for item in booked:
        if item.dock_id != dock_id:
            continue
        if item.appointment_number == ignore_number:
            continue
        if exclude_at_dock and item.status is AppointmentStatus.AT_DOCK:
            continue
        if item.status not in (
            AppointmentStatus.REQUESTED,
            AppointmentStatus.CONFIRMED,
            AppointmentStatus.ARRIVED,
            AppointmentStatus.AT_DOCK,
        ):
            continue
        candidates.append(item)
    if not candidates:
        return None
    next_item = min(candidates, key=lambda item: (item.slot.start_utc, item.appointment_number or ""))
    if next_item.appointment_number is None:
        return None
    return NextReservedView(
        number=next_item.appointment_number,
        start_at=next_item.slot.start_utc,
    )
