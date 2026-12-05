"""Horarios libres de un sitio para un día."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import AvailableStartView
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, redact_slots_for_client
from qct.modules.yms.domain.available_slots import available_starts
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Dock, DockDirection, DockKind
from qct.modules.yms.domain.duration import validate_appointment_duration
from qct.modules.yms.domain.errors import SiteNotFound, YmsError
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.site_closure import SiteClosure
from qct.modules.yms.domain.site_time import local_day_bounds
from qct.modules.yms.domain.slot import Slot
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetAvailableSlots:
    site_id: int
    day: date
    duration_minutes: int
    scope: ClientScope
    now: datetime


class GetAvailableSlotsHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        repository: AppointmentRepository,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._repository = repository

    def __call__(self, query: GetAvailableSlots) -> tuple[AvailableStartView, ...]:
        now = query.now.astimezone(timezone.utc)
        with self._uow:
            site = None
            for row in self._catalog.sites(active_only=False):
                if row.id == query.site_id:
                    site = row
                    break
            if site is None:
                raise SiteNotFound(f"site {query.site_id} not found")
            if not site.is_active:
                raise YmsError(f"site {query.site_id} is inactive")

            validate_appointment_duration(
                query.duration_minutes,
                min_appointment_minutes=site.min_appointment_minutes,
                duration_step_minutes=site.duration_step_minutes,
            )

            tz = ZoneInfo(site.timezone)
            day_start, day_end = local_day_bounds(query.day, tz)
            window = Slot(start_utc=day_start, end_utc=day_end)

            dock_rows = self._catalog.docks(query.site_id)
            docks = tuple(
                Dock(
                    id=row.id,
                    site_id=row.site_id,
                    code=row.code,
                    name=row.name,
                    direction=DockDirection(row.direction),
                    is_active=row.is_active,
                    out_of_service_note=row.out_of_service_note,
                    kind=DockKind(row.kind),
                )
                for row in dock_rows
            )
            booked: list[BookedSlot] = []
            for dock in docks:
                booked.extend(self._repository.booked_slots(dock.id, window))

            windows = tuple(
                OperatingWindow(row.weekday, row.opens_at, row.closes_at)
                for row in self._catalog.operating_windows(site.id)
            )
            closures = tuple(
                SiteClosure(closed_on=row.closed_on, reason=row.reason)
                for row in self._catalog.closures(site.id, query.day, query.day)
            )
            starts = available_starts(
                windows,
                docks,
                tuple(booked),
                query.day,
                query.duration_minutes,
                tz,
                now,
                closures=closures,
            )
            views = tuple(
                AvailableStartView(
                    start_utc=item.start_utc,
                    duration_minutes=item.duration_minutes,
                    dock_ids=item.dock_ids,
                )
                for item in starts
            )
            if query.scope.hide_docks:
                return redact_slots_for_client(views)
            return views
