"""Crea una cita confirmada con muelle sugerido (solo personal)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.commands.request_appointment import (
    require_active_client,
    require_active_site,
)
from qct.modules.yms.application.dto import CreateAppointmentResult
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.appointment import (
    Appointment,
    AppointmentReference,
    AppointmentSource,
)
from qct.modules.yms.domain.conflicts import ensure_dock_free
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.errors import DockNotAvailable, InvalidSlot
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.operating_window import OperatingWindow, ensure_within_windows
from qct.modules.yms.domain.site_closure import SiteClosure, ensure_site_open
from qct.modules.yms.domain.site_time import to_local
from qct.modules.yms.domain.slot import Slot
from qct.shared.ports import UnitOfWork

_ET = ZoneInfo("America/New_York")


@dataclass(frozen=True, slots=True)
class CreateConfirmedAppointment:
    site_id: int
    client_id: int
    start_at: datetime
    duration_minutes: int
    suggested_dock_id: int
    references: tuple[AppointmentReference, ...]
    notify_emails: tuple[str, ...]
    notes: str | None
    carrier: str | None
    vehicle_type: str | None
    container_or_trailer: str | None
    plate: str | None
    driver_name: str | None
    driver_phone: str | None
    expected_pallets: int | None
    expected_cartons: int | None
    actor_user_id: int
    scope: ClientScope
    now: datetime


class CreateConfirmedAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: CreateConfirmedAppointment) -> CreateAppointmentResult:
        require_company(command.scope, action="create confirmed appointments")
        now = command.now.astimezone(timezone.utc)
        with self._uow:
            site = require_active_site(self._catalog, command.site_id)
            require_active_client(self._catalog, command.client_id)

            if command.start_at.tzinfo is None:
                raise InvalidSlot("start_at must include a timezone")
            start = command.start_at.astimezone(timezone.utc)
            slot = Slot(
                start_utc=start,
                end_utc=start + timedelta(minutes=command.duration_minutes),
            )
            if slot.start_utc < now:
                raise InvalidSlot("start_at must not be in the past")

            tz = ZoneInfo(site.timezone)
            local_day = to_local(slot.start_utc, tz).date()
            closures = tuple(
                SiteClosure(closed_on=row.closed_on, reason=row.reason)
                for row in self._catalog.closures(site.id, local_day, local_day)
            )
            ensure_site_open(local_day, closures)
            windows = tuple(
                OperatingWindow(row.weekday, row.opens_at, row.closes_at)
                for row in self._catalog.operating_windows(site.id)
            )
            ensure_within_windows(slot, windows, tz)

            dock = self._repository.lock_dock(site.id, command.suggested_dock_id)
            if not dock.can_serve(Direction.INBOUND):
                raise DockNotAvailable(
                    f"dock {dock.id} cannot serve inbound"
                )

            booked = self._repository.booked_slots(dock.id, slot)
            ensure_dock_free(dock.id, slot, booked)

            year = now.astimezone(_ET).year
            number = self._repository.next_number(year)
            appointment, change = Appointment.create_confirmed(
                number=number,
                site_id=site.id,
                client_id=command.client_id,
                slot=slot,
                suggested_dock_id=dock.id,
                references=command.references,
                notify_emails=command.notify_emails,
                notes=command.notes,
                carrier=command.carrier,
                vehicle_type=command.vehicle_type,
                container_or_trailer=command.container_or_trailer,
                plate=command.plate,
                driver_name=command.driver_name,
                driver_phone=command.driver_phone,
                expected_pallets=command.expected_pallets,
                expected_cartons=command.expected_cartons,
                source=AppointmentSource.MANUAL,
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
            )
            self._repository.add(appointment, change)
            return CreateAppointmentResult(
                number=appointment.number,
                status=appointment.status,
                start_at=appointment.slot.start_utc,
                end_at=appointment.slot.end_utc,
                site_id=appointment.site_id,
                client_id=appointment.client_id,
                suggested_dock_id=appointment.suggested_dock_id,
                version=appointment.version,
                site_timezone=site.timezone,
            )
