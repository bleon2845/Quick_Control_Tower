"""Puertos de YMS. Sin SQL."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, Sequence

from qct.modules.yms.application.dto import (
    AppointmentDetailRow,
    BoardAppointmentRow,
    ClientContactRow,
    ClientRow,
    DockRow,
    OperatingWindowRow,
    ReasonCodeRow,
    SiteClosureRow,
    SiteRow,
)
from qct.modules.yms.domain.appointment import Appointment
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Dock
from qct.modules.yms.domain.history import ScheduleChange, StatusChange
from qct.modules.yms.domain.slot import Slot


class AppointmentRepository(Protocol):
    def next_number(self, year: int) -> str:
        """UPSERT del contador. El año lo pasa el llamador (año local America/New_York)."""

    def add(self, appointment: Appointment, change: StatusChange) -> int: ...

    def get(
        self, number: str, *, for_update: bool = False
    ) -> tuple[Appointment, tuple[StatusChange, ...]]: ...

    def save(
        self,
        appointment: Appointment,
        *,
        expected_version: int,
        change: StatusChange,
        schedule_change: ScheduleChange | None = None,
    ) -> None: ...

    def lock_dock(self, site_id: int, dock_id: int) -> Dock: ...

    def booked_slots(self, dock_id: int, window: Slot) -> tuple[BookedSlot, ...]: ...


class CatalogReadModel(Protocol):
    def sites(self, *, active_only: bool = True) -> tuple[SiteRow, ...]: ...

    def docks(self, site_id: int) -> tuple[DockRow, ...]: ...

    def operating_windows(self, site_id: int) -> tuple[OperatingWindowRow, ...]: ...

    def closures(
        self, site_id: int, from_day: date, to_day: date
    ) -> tuple[SiteClosureRow, ...]: ...

    def clients(self, *, active_only: bool = True) -> tuple[ClientRow, ...]: ...

    def client_by_shortname(self, shortname: str) -> ClientRow | None: ...

    def client_contacts(self, client_id: int) -> tuple[ClientContactRow, ...]: ...

    def reason_codes(self, action: str) -> tuple[ReasonCodeRow, ...]: ...


class AppointmentReadModel(Protocol):
    def board(
        self,
        site_id: int,
        day_start_utc: datetime,
        day_end_utc: datetime,
        client_id: int | None,
    ) -> tuple[BoardAppointmentRow, ...]: ...

    def live_on_site(
        self, site_id: int, now: datetime
    ) -> tuple[BoardAppointmentRow, ...]:
        """arrived/at_dock (cualquier día), confirmed en el slot actual, o confirmed con start en las próximas 24 h."""

    def detail(self, number: str, client_id: int | None) -> AppointmentDetailRow | None: ...
