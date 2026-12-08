"""Horas finales válidas para un inicio dado."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.available_ends import available_end_times
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection, DockKind
from qct.modules.yms.domain.errors import SiteNotFound, YmsError
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.site_closure import SiteClosure
from qct.modules.yms.domain.site_time import local_day_bounds
from qct.modules.yms.domain.slot import Slot
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetAvailableEnds:
    site_id: int
    day: date
    start_at: datetime
    scope: ClientScope
    now: datetime
    direction: Direction = Direction.INBOUND


class GetAvailableEndsHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        catalog: CatalogReadModel,
        repository: AppointmentRepository,
    ) -> None:
        self._uow = uow
        self._catalog = catalog
        self._repository = repository

    def __call__(self, query: GetAvailableEnds) -> tuple[datetime, ...]:
        _ = query.scope  # ends never expose dock ids
        now = query.now.astimezone(timezone.utc)
        with self._uow:
            site = self._catalog.site_by_id(query.site_id)
            if site is None:
                raise SiteNotFound(f"site {query.site_id} not found")
            if not site.is_active:
                raise YmsError(f"site {query.site_id} is inactive")

            if query.start_at.tzinfo is None:
                raise YmsError("start_at must include a timezone")
            start = query.start_at.astimezone(timezone.utc)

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
            booked = self._repository.booked_slots_for_docks(
                tuple(dock.id for dock in docks), window
            )

            windows = tuple(
                OperatingWindow(row.weekday, row.opens_at, row.closes_at)
                for row in self._catalog.operating_windows(site.id)
            )
            closures = tuple(
                SiteClosure(closed_on=row.closed_on, reason=row.reason)
                for row in self._catalog.closures(site.id, query.day, query.day)
            )
            return available_end_times(
                windows=windows,
                docks=docks,
                booked=booked,
                day=query.day,
                start_utc=start,
                tz=tz,
                now=now,
                min_appointment_minutes=site.min_appointment_minutes,
                duration_step_minutes=site.duration_step_minutes,
                closures=closures,
                direction=query.direction,
            )
