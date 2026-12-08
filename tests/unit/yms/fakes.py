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
from qct.modules.yms.domain.config_impact import ActiveAppointmentImpact
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Dock, DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    ClosureAlreadyExists,
    ClosureNotFound,
    ConfigVersionConflict,
    DockCodeExists,
    DockNotAvailable,
    DockNotFound,
    SiteNotFound,
    VersionConflict,
)
from qct.modules.yms.domain.history import ScheduleChange, StatusChange
from qct.modules.yms.domain.operating_window import OperatingWindow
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

    def site_by_id(self, site_id: int) -> SiteRow | None:
        for row in self.sites_rows:
            if row.id == site_id:
                return row
        return None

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

    def last_config_changes(self, site_id: int) -> dict[str, None]:
        del site_id
        return {
            "weekly_hours": None,
            "tolerances": None,
            "closures": None,
            "docks": None,
        }


@dataclass
class FakeAppointmentRepo:
    counter: dict[int, int] = field(default_factory=dict)
    by_number: dict[str, Appointment] = field(default_factory=dict)
    history: dict[str, list[StatusChange]] = field(default_factory=dict)
    docks: dict[int, Dock] = field(default_factory=dict)
    booked: list[BookedSlot] = field(default_factory=list)
    locked: list[int] = field(default_factory=list)
    booked_slots_calls: int = 0
    booked_slots_for_docks_calls: int = 0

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
        self.booked_slots_calls += 1
        return self.booked_slots_for_docks((dock_id,), window)

    def at_dock_number(self, dock_id: int) -> str | None:
        for item in self.booked:
            if item.dock_id == dock_id and item.status is AppointmentStatus.AT_DOCK:
                return item.appointment_number
        for appointment in self.by_number.values():
            if (
                appointment.dock_id == dock_id
                and appointment.status is AppointmentStatus.AT_DOCK
            ):
                return appointment.number
        return None

    def booked_slots_for_docks(
        self, dock_ids: tuple[int, ...], window: Slot
    ) -> tuple[BookedSlot, ...]:
        self.booked_slots_for_docks_calls += 1
        wanted = set(dock_ids)
        return tuple(
            item
            for item in self.booked
            if item.dock_id in wanted
            and item.slot.start_utc < window.end_utc
            and item.slot.end_utc > window.start_utc
        )


def sample_site(
    *,
    site_id: int = 1,
    active: bool = True,
    updated_at: datetime | None = None,
) -> SiteRow:
    return SiteRow(
        id=site_id,
        code="MIA-FF",
        name="Miami Fulfillment",
        timezone="America/New_York",
        mode=SiteMode.MINTSOFT_WMS,
        late_tolerance_minutes=15,
        no_show_after_minutes=30,
        is_active=active,
        updated_at=updated_at or datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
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


@dataclass
class FakeSiteSettingsRepository:
    catalog: FakeCatalog
    active: list[ActiveAppointmentImpact] = field(default_factory=list)
    logs: list[dict] = field(default_factory=list)
    next_closure_id: int = 1
    next_dock_id: int = 100

    def lock_site(self, site_id: int) -> SiteRow:
        for row in self.catalog.sites_rows:
            if row.id == site_id:
                return row
        raise SiteNotFound(f"site {site_id} not found")

    def assert_site_version(self, site_id: int, expected_updated_at: datetime) -> SiteRow:
        site = self.lock_site(site_id)
        if site.updated_at is None or site.updated_at != expected_updated_at:
            raise ConfigVersionConflict()
        return site

    def replace_operating_windows(
        self,
        site_id: int,
        windows: tuple[OperatingWindow, ...],
        *,
        actor_ref: str,
    ) -> None:
        del actor_ref
        self.catalog.windows = [
            row for row in self.catalog.windows if row.site_id != site_id
        ]
        self.catalog.windows.extend(
            OperatingWindowRow(
                site_id=site_id,
                weekday=window.weekday,
                opens_at=window.opens_at,
                closes_at=window.closes_at,
            )
            for window in windows
        )

    def update_tolerances(
        self,
        site_id: int,
        *,
        late_tolerance_minutes: int,
        no_show_after_minutes: int,
        min_appointment_minutes: int,
        duration_step_minutes: int,
        actor_ref: str,
    ) -> SiteRow:
        del actor_ref
        updated: list[SiteRow] = []
        for row in self.catalog.sites_rows:
            if row.id == site_id:
                updated.append(
                    SiteRow(
                        id=row.id,
                        code=row.code,
                        name=row.name,
                        timezone=row.timezone,
                        mode=row.mode,
                        late_tolerance_minutes=late_tolerance_minutes,
                        no_show_after_minutes=no_show_after_minutes,
                        min_appointment_minutes=min_appointment_minutes,
                        duration_step_minutes=duration_step_minutes,
                        is_active=row.is_active,
                        updated_at=row.updated_at,
                    )
                )
            else:
                updated.append(row)
        self.catalog.sites_rows = updated
        return self.lock_site(site_id)

    def add_closure(
        self,
        site_id: int,
        *,
        closed_on: date,
        reason: str,
        source: str,
        actor_ref: str,
    ) -> SiteClosureRow:
        for row in self.catalog.closures_rows:
            if row.site_id == site_id and row.closed_on == closed_on:
                raise ClosureAlreadyExists(f"closure already exists on {closed_on.isoformat()}")
        row = SiteClosureRow(
            id=self.next_closure_id,
            site_id=site_id,
            closed_on=closed_on,
            reason=reason,
            source=source,
            created_at=datetime.now(timezone.utc),
            created_by=actor_ref,
        )
        self.next_closure_id += 1
        self.catalog.closures_rows.append(row)
        return row

    def remove_closure(self, site_id: int, closure_id: int) -> SiteClosureRow:
        for index, row in enumerate(self.catalog.closures_rows):
            if row.site_id == site_id and row.id == closure_id:
                return self.catalog.closures_rows.pop(index)
        raise ClosureNotFound(f"closure {closure_id} not found")

    def add_closures_bulk(
        self,
        site_id: int,
        items: tuple[tuple[date, str], ...],
        *,
        source: str,
        actor_ref: str,
    ) -> int:
        inserted = 0
        for closed_on, reason in items:
            try:
                self.add_closure(
                    site_id,
                    closed_on=closed_on,
                    reason=reason,
                    source=source,
                    actor_ref=actor_ref,
                )
                inserted += 1
            except ClosureAlreadyExists:
                continue
        return inserted

    def create_dock(
        self,
        site_id: int,
        *,
        code: str,
        name: str,
        kind: DockKind,
        direction: DockDirection,
        sort_order: int,
        actor_ref: str,
    ) -> DockRow:
        del actor_ref
        for row in self.catalog.docks_rows:
            if row.site_id == site_id and row.code == code:
                raise DockCodeExists(f"dock code {code!r} already exists")
        row = DockRow(
            id=self.next_dock_id,
            site_id=site_id,
            code=code,
            name=name,
            direction=direction,
            is_active=True,
            out_of_service_note=None,
            sort_order=sort_order,
            kind=kind,
        )
        self.next_dock_id += 1
        self.catalog.docks_rows.append(row)
        return row

    def update_dock(
        self,
        site_id: int,
        dock_id: int,
        *,
        name: str,
        kind: DockKind,
        direction: DockDirection,
        sort_order: int,
        is_active: bool,
        out_of_service_note: str | None,
        actor_ref: str,
    ) -> DockRow:
        del actor_ref
        for index, row in enumerate(self.catalog.docks_rows):
            if row.site_id == site_id and row.id == dock_id:
                updated = DockRow(
                    id=row.id,
                    site_id=row.site_id,
                    code=row.code,
                    name=name,
                    direction=direction,
                    is_active=is_active,
                    out_of_service_note=out_of_service_note,
                    sort_order=sort_order,
                    kind=kind,
                )
                self.catalog.docks_rows[index] = updated
                return updated
        raise DockNotFound(f"dock {dock_id} not found for site {site_id}")

    def touch_site(self, site_id: int, *, actor_ref: str) -> SiteRow:
        del actor_ref
        bumped = datetime.now(timezone.utc)
        updated: list[SiteRow] = []
        for row in self.catalog.sites_rows:
            if row.id == site_id:
                updated.append(
                    SiteRow(
                        id=row.id,
                        code=row.code,
                        name=row.name,
                        timezone=row.timezone,
                        mode=row.mode,
                        late_tolerance_minutes=row.late_tolerance_minutes,
                        no_show_after_minutes=row.no_show_after_minutes,
                        is_active=row.is_active,
                        updated_at=bumped,
                    )
                )
            else:
                updated.append(row)
        self.catalog.sites_rows = updated
        return self.lock_site(site_id)

    def log_change(
        self,
        site_id: int,
        *,
        section: str,
        previous_value: dict,
        new_value: dict,
        actor_ref: str,
        occurred_at: datetime,
    ) -> None:
        self.logs.append(
            {
                "site_id": site_id,
                "section": section,
                "previous_value": previous_value,
                "new_value": new_value,
                "actor_ref": actor_ref,
                "occurred_at": occurred_at,
            }
        )

    def future_active_appointments(
        self, site_id: int, *, now: datetime
    ) -> tuple[ActiveAppointmentImpact, ...]:
        del site_id, now
        return tuple(self.active)
