"""Puertos de YMS. Sin SQL."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, Sequence

from qct.modules.yms.application.dto import (
    AppointmentDetailRow,
    BoardAppointmentRow,
    ClientContactRow,
    ClientRow,
    ConfigChangeRow,
    DockRow,
    OperatingWindowRow,
    ReasonCodeRow,
    SiteClosureRow,
    SiteRow,
)
from qct.modules.yms.domain.appointment import Appointment
from qct.modules.yms.domain.config_impact import ActiveAppointmentImpact
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Dock, DockDirection, DockKind
from qct.modules.yms.domain.history import ScheduleChange, StatusChange
from qct.modules.yms.domain.operating_window import OperatingWindow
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

    def booked_slots_for_docks(
        self, dock_ids: tuple[int, ...], window: Slot
    ) -> tuple[BookedSlot, ...]: ...

    def at_dock_number(self, dock_id: int) -> str | None:
        """Número de la cita en estado at_dock en ese muelle, si hay alguna."""


class CatalogReadModel(Protocol):
    def sites(self, *, active_only: bool = True) -> tuple[SiteRow, ...]: ...

    def site_by_id(self, site_id: int) -> SiteRow | None: ...

    def docks(self, site_id: int) -> tuple[DockRow, ...]: ...

    def operating_windows(self, site_id: int) -> tuple[OperatingWindowRow, ...]: ...

    def closures(
        self, site_id: int, from_day: date, to_day: date
    ) -> tuple[SiteClosureRow, ...]: ...

    def clients(self, *, active_only: bool = True) -> tuple[ClientRow, ...]: ...

    def client_by_shortname(self, shortname: str) -> ClientRow | None: ...

    def client_contacts(self, client_id: int) -> tuple[ClientContactRow, ...]: ...

    def reason_codes(self, action: str) -> tuple[ReasonCodeRow, ...]: ...

    def last_config_changes(
        self, site_id: int
    ) -> dict[str, ConfigChangeRow | None]: ...


class SiteSettingsRepository(Protocol):
    def lock_site(self, site_id: int) -> SiteRow: ...

    def assert_site_version(
        self, site_id: int, expected_updated_at: datetime
    ) -> SiteRow: ...

    def replace_operating_windows(
        self,
        site_id: int,
        windows: tuple[OperatingWindow, ...],
        *,
        actor_ref: str,
    ) -> None: ...

    def update_tolerances(
        self,
        site_id: int,
        *,
        late_tolerance_minutes: int,
        no_show_after_minutes: int,
        min_appointment_minutes: int,
        duration_step_minutes: int,
        actor_ref: str,
    ) -> SiteRow: ...

    def add_closure(
        self,
        site_id: int,
        *,
        closed_on: date,
        reason: str,
        source: str,
        actor_ref: str,
    ) -> SiteClosureRow: ...

    def remove_closure(self, site_id: int, closure_id: int) -> SiteClosureRow: ...

    def add_closures_bulk(
        self,
        site_id: int,
        items: tuple[tuple[date, str], ...],
        *,
        source: str,
        actor_ref: str,
    ) -> int: ...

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
    ) -> DockRow: ...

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
    ) -> DockRow: ...

    def touch_site(self, site_id: int, *, actor_ref: str) -> SiteRow: ...

    def log_change(
        self,
        site_id: int,
        *,
        section: str,
        previous_value: dict,
        new_value: dict,
        actor_ref: str,
        occurred_at: datetime,
    ) -> None: ...

    def future_active_appointments(
        self, site_id: int, *, now: datetime
    ) -> tuple[ActiveAppointmentImpact, ...]: ...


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
