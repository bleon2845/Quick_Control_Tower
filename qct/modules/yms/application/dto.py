"""DTOs de lectura de YMS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

from qct.modules.yms.domain.appointment import AppointmentReference, AppointmentSource, ReferenceType
from qct.modules.yms.domain.board_kpis import BoardKpis
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType
from qct.modules.yms.domain.dock import Direction, DockDirection, DockKind
from qct.modules.yms.domain.dock_live import DockLiveState
from qct.modules.yms.domain.history import ScheduleChange, StatusChange, StateDuration
from qct.modules.yms.domain.site import SiteMode
from qct.modules.yms.domain.status import AppointmentStatus


@dataclass(frozen=True, slots=True)
class SiteRow:
    id: int
    code: str
    name: str
    timezone: str
    mode: SiteMode
    late_tolerance_minutes: int
    no_show_after_minutes: int
    is_active: bool
    updated_at: datetime | None = None
    min_appointment_minutes: int = 30
    duration_step_minutes: int = 30


@dataclass(frozen=True, slots=True)
class DockRow:
    id: int
    site_id: int
    code: str
    name: str
    direction: DockDirection
    is_active: bool
    out_of_service_note: str | None
    sort_order: int
    kind: DockKind = DockKind.DOCK
    updated_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class OperatingWindowRow:
    site_id: int
    weekday: int
    opens_at: time
    closes_at: time


@dataclass(frozen=True, slots=True)
class SiteClosureRow:
    site_id: int
    closed_on: date
    reason: str
    source: str
    id: int | None = None
    created_at: datetime | None = None
    created_by: str | None = None


@dataclass(frozen=True, slots=True)
class ConfigChangeRow:
    site_id: int
    section: str
    previous_value: dict
    new_value: dict
    occurred_at: datetime
    actor_ref: str


@dataclass(frozen=True, slots=True)
class SiteSettingsResult:
    site: SiteRow
    windows: tuple[OperatingWindowRow, ...]
    closures: tuple[SiteClosureRow, ...]
    docks: tuple[DockRow, ...]
    last_changes: dict[str, ConfigChangeRow | None]


@dataclass(frozen=True, slots=True)
class UsHolidayPreviewRow:
    observed_on: date
    name: str
    already_exists: bool
    is_past: bool


@dataclass(frozen=True, slots=True)
class ClientRow:
    id: int
    shortname: str
    name: str
    mintsoft_client_id: int | None
    is_active: bool


@dataclass(frozen=True, slots=True)
class ClientContactRow:
    id: int
    client_id: int
    email: str
    name: str | None
    notify: bool


@dataclass(frozen=True, slots=True)
class ReasonCodeRow:
    action: str
    code: str
    label_en: str
    label_es: str
    sort_order: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class NextReservedView:
    number: str
    start_at: datetime


@dataclass(frozen=True, slots=True)
class DockOptionView:
    dock_id: int
    code: str
    kind: str
    direction: str
    is_active: bool
    out_of_service_note: str | None
    can_serve: bool
    available: bool
    busy_with: str | None
    next_reserved: NextReservedView | None = None


@dataclass(frozen=True, slots=True)
class BoardAppointmentRow:
    number: str
    status: AppointmentStatus
    start_at: datetime
    end_at: datetime
    suggested_dock_id: int | None
    dock_id: int | None
    client_id: int
    client_shortname: str
    client_name: str
    references: tuple[AppointmentReference, ...]
    reschedule_count: int
    arrived_late: bool
    arrived_at: datetime | None
    docked_at: datetime | None
    completed_at: datetime | None
    direction: Direction
    source: AppointmentSource
    receiving_type: ReceivingType = ReceivingType.NORMAL
    material_type: MaterialType | None = None
    expected_pallets: int | None = None
    expected_cartons: int | None = None
    plate: str | None = None
    vehicle_type: str | None = None


@dataclass(frozen=True, slots=True)
class AppointmentDetailRow:
    number: str
    status: AppointmentStatus
    site_id: int
    client_id: int
    client_shortname: str
    client_name: str
    direction: Direction
    start_at: datetime
    end_at: datetime
    suggested_dock_id: int | None
    dock_id: int | None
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
    source: AppointmentSource
    source_ref: str | None
    arrived_late: bool
    arrived_at: datetime | None
    docked_at: datetime | None
    completed_at: datetime | None
    captured_plate: str | None
    plate_confidence: float | None
    reschedule_count: int
    version: int
    status_history: tuple[StatusChange, ...]
    schedule_history: tuple[ScheduleChange, ...]
    receiving_type: ReceivingType = ReceivingType.NORMAL
    material_type: MaterialType | None = None


@dataclass(frozen=True, slots=True)
class AvailableStartView:
    start_utc: datetime
    duration_minutes: int
    dock_ids: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class DockBoardDockView:
    id: int
    code: str
    name: str
    direction: DockDirection
    is_active: bool
    out_of_service_note: str | None
    live_state: DockLiveState
    current_number: str | None
    next_number: str | None
    minutes_in_operation: int | None
    appointments: tuple[BoardAppointmentRow, ...]
    kind: DockKind = DockKind.DOCK
    current_appointment: BoardAppointmentRow | None = None


@dataclass(frozen=True, slots=True)
class DockBoardResult:
    site_id: int
    site_timezone: str
    site_late_tolerance_minutes: int
    site_no_show_after_minutes: int
    day: date
    is_today: bool
    window_start_utc: datetime | None
    window_end_utc: datetime | None
    docks: tuple[DockBoardDockView, ...]
    request_lane: tuple[BoardAppointmentRow, ...]
    appointments: tuple[BoardAppointmentRow, ...]
    kpis: BoardKpis
    closure_reason: str | None = None


@dataclass(frozen=True, slots=True)
class AppointmentDetailResult:
    detail: AppointmentDetailRow
    state_durations: tuple[StateDuration, ...]
    allowed_actions: tuple[str, ...]
    site_timezone: str
    site_late_tolerance_minutes: int = 15
    site_no_show_after_minutes: int = 30
    revert_to: str | None = None


@dataclass(frozen=True, slots=True)
class CreateAppointmentResult:
    number: str
    status: AppointmentStatus
    start_at: datetime
    end_at: datetime
    site_id: int
    client_id: int
    suggested_dock_id: int | None
    version: int
    site_timezone: str
