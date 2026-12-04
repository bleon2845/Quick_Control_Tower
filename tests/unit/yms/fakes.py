"""Fakes en memoria para protocolos YMS."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone

from qct.modules.yms.application.dto import (
    AppointmentDetailRow,
    BoardAppointmentRow,
    ClientRow,
    DockRow,
    OperatingWindowRow,
    ReasonCodeRow,
    SiteClosureRow,
    SiteRow,
)
from qct.modules.yms.domain.appointment import Appointment, AppointmentReference
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Dock, DockDirection, DockKind
from qct.modules.yms.domain.errors import AppointmentNotFound, DockNotAvailable, VersionConflict
from qct.modules.yms.domain.history import ScheduleChange, StatusChange
from qct.modules.yms.domain.site import SiteMode
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentStatus


class FakeUnitOfWork:
    def __enter__(self) -> FakeUnitOfWork:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def publish(self, event: object) -> None:
        raise RuntimeError("no outbox")


@dataclass
class FakeCatalog:
    sites_rows: list[SiteRow] = field(default_factory=list)
    docks_rows: list[DockRow] = field(default_factory=list)
    windows: list[OperatingWindowRow] = field(default_factory=list)
    closures_rows: list[SiteClosureRow] = field(default_factory=list)
    clients_rows: list[ClientRow] = field(default_factory=list)
    reasons: list[ReasonCodeRow] = field(default_factory=list)

    def sites(self, *, active_only: bool = True) -> tuple[SiteRow, ...]:
        rows = self.sites_rows
        if active_only:
            rows = [row for row in rows if row.is_active]
        return tuple(rows)

    def docks(self, site_id: int) -> tuple[DockRow, ...]:
        return tuple(row for row in self.docks_rows if row.site_id == site_id)

    def operating_windows(self, site_id: int) -> tuple[OperatingWindowRow, ...]:
        return tuple(row for row in self.windows if row.site_id == site_id)

    def closures(
        self, site_id: int, from_day: date, to_day: date
    ) -> tuple[SiteClosureRow, ...]:
        return tuple(
            row
            for row in self.closures_rows
            if row.site_id == site_id and from_day <= row.closed_on <= to_day
        )

    def clients(self, *, active_only: bool = True) -> tuple[ClientRow, ...]:
        rows = self.clients_rows
        if active_only:
            rows = [row for row in rows if row.is_active]
        return tuple(rows)

    def client_by_shortname(self, shortname: str) -> ClientRow | None:
        key = shortname.casefold()
        for row in self.clients_rows:
            if row.shortname.casefold() == key and row.is_active:
                return row
        return None

    def client_contacts(self, client_id: int) -> tuple:
        return ()

    def reason_codes(self, action: str) -> tuple[ReasonCodeRow, ...]:
        return tuple(row for row in self.reasons if row.action == action)


@dataclass
class FakeAppointmentRepo:
    counter: dict[int, int] = field(default_factory=dict)
    by_number: dict[str, Appointment] = field(default_factory=dict)
    history: dict[str, list[StatusChange]] = field(default_factory=dict)
    docks: dict[int, Dock] = field(default_factory=dict)
    booked: list[BookedSlot] = field(default_factory=list)
    locked: list[int] = field(default_factory=list)

    def next_number(self, year: int) -> str:
        self.counter[year] = self.counter.get(year, 0) + 1
        return f"APT-{year % 100:02d}-{self.counter[year]:05d}"

    def add(self, appointment: Appointment, change: StatusChange) -> int:
        self.by_number[appointment.number] = appointment
        self.history.setdefault(appointment.number, []).append(change)
        return len(self.by_number)

    def get(
        self, number: str, *, for_update: bool = False
    ) -> tuple[Appointment, tuple[StatusChange, ...]]:
        del for_update
        if number not in self.by_number:
            raise AppointmentNotFound(number)
        return self.by_number[number], tuple(self.history.get(number, ()))

    def save(
        self,
        appointment: Appointment,
        *,
        expected_version: int,
        change: StatusChange,
        schedule_change: ScheduleChange | None = None,
    ) -> None:
        del schedule_change
        current = self.by_number.get(appointment.number)
        if current is None or current.version != expected_version:
            raise VersionConflict("version")
        self.by_number[appointment.number] = appointment
        self.history.setdefault(appointment.number, []).append(change)

    def lock_dock(self, site_id: int, dock_id: int) -> Dock:
        dock = self.docks.get(dock_id)
        if dock is None or dock.site_id != site_id:
            raise DockNotAvailable("missing dock")
        self.locked.append(dock_id)
        return dock

    def booked_slots(self, dock_id: int, window: Slot) -> tuple[BookedSlot, ...]:
        return tuple(
            item
            for item in self.booked
            if item.dock_id == dock_id
            and item.slot.start_utc < window.end_utc
            and item.slot.end_utc > window.start_utc
        )


def sample_site(*, site_id: int = 1, active: bool = True) -> SiteRow:
    return SiteRow(
        id=site_id,
        code="MIA-FF",
        name="Miami Fulfillment",
        timezone="America/New_York",
        mode=SiteMode.MINTSOFT_WMS,
        late_tolerance_minutes=15,
        no_show_after_minutes=30,
        is_active=active,
    )


def sample_client(*, client_id: int = 10, shortname: str = "LANDERS") -> ClientRow:
    return ClientRow(
        id=client_id,
        shortname=shortname,
        name=shortname.title(),
        mintsoft_client_id=None,
        is_active=True,
    )


def sample_dock(
    *,
    dock_id: int = 1,
    site_id: int = 1,
    direction: DockDirection = DockDirection.INBOUND,
    active: bool = True,
    kind: DockKind = DockKind.DOCK,
) -> DockRow:
    return DockRow(
        id=dock_id,
        site_id=site_id,
        code=f"D-{dock_id:02d}" if kind is DockKind.DOCK else f"RAMP-{dock_id:02d}",
        name=f"Dock {dock_id}" if kind is DockKind.DOCK else "Ramp (oversized)",
        direction=direction,
        is_active=active,
        out_of_service_note=None,
        sort_order=dock_id,
        kind=kind,
    )


def weekday_window(site_id: int, weekday: int, opens: str = "06:00", closes: str = "18:00") -> OperatingWindowRow:
    oh, om = map(int, opens.split(":"))
    ch, cm = map(int, closes.split(":"))
    return OperatingWindowRow(
        site_id=site_id,
        weekday=weekday,
        opens_at=time(oh, om),
        closes_at=time(ch, cm),
    )
