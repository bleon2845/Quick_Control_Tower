"""Esquemas HTTP de YMS."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from qct.modules.yms.application.dto import (
    AppointmentDetailResult,
    AvailableStartView,
    ClientRow,
    CreateAppointmentResult,
    DockBoardResult,
    DockRow,
    ReasonCodeRow,
    SiteSettingsResult,
    SiteRow,
    UsHolidayPreviewRow,
)
from qct.modules.yms.domain.vehicle_types import VehicleTypeCode


class SiteOut(BaseModel):
    id: int
    code: str
    name: str
    timezone: str
    mode: str
    late_tolerance_minutes: int
    no_show_after_minutes: int
    min_appointment_minutes: int
    duration_step_minutes: int
    is_active: bool

    @classmethod
    def from_row(cls, row: SiteRow) -> SiteOut:
        return cls(
            id=row.id,
            code=row.code,
            name=row.name,
            timezone=row.timezone,
            mode=row.mode.value,
            late_tolerance_minutes=row.late_tolerance_minutes,
            no_show_after_minutes=row.no_show_after_minutes,
            min_appointment_minutes=row.min_appointment_minutes,
            duration_step_minutes=row.duration_step_minutes,
            is_active=row.is_active,
        )


class DockOut(BaseModel):
    id: int
    site_id: int
    code: str
    name: str
    direction: str
    is_active: bool
    out_of_service_note: str | None
    sort_order: int
    kind: str

    @classmethod
    def from_row(cls, row: DockRow) -> DockOut:
        return cls(
            id=row.id,
            site_id=row.site_id,
            code=row.code,
            name=row.name,
            direction=row.direction.value,
            is_active=row.is_active,
            out_of_service_note=row.out_of_service_note,
            sort_order=row.sort_order,
            kind=row.kind.value,
        )


class ClientOut(BaseModel):
    id: int
    shortname: str
    name: str
    mintsoft_client_id: int | None
    is_active: bool

    @classmethod
    def from_row(cls, row: ClientRow) -> ClientOut:
        return cls(
            id=row.id,
            shortname=row.shortname,
            name=row.name,
            mintsoft_client_id=row.mintsoft_client_id,
            is_active=row.is_active,
        )


class ReasonCodeOut(BaseModel):
    action: str
    code: str
    label_en: str
    label_es: str
    sort_order: int

    @classmethod
    def from_row(cls, row: ReasonCodeRow) -> ReasonCodeOut:
        return cls(
            action=row.action,
            code=row.code,
            label_en=row.label_en,
            label_es=row.label_es,
            sort_order=row.sort_order,
        )


class ReferenceIn(BaseModel):
    type: Literal["asn", "po", "bl", "container"]
    value: str = Field(min_length=1)

    @field_validator("value")
    @classmethod
    def strip_value(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("value must not be empty")
        return cleaned


class CreateAppointmentIn(BaseModel):
    """Solicitud de cita.

    La API recibe ``start_at`` + ``duration_minutes``; el fin se deriva
    (``end_at = start_at + duration_minutes``). La duración debe cumplir el
    mínimo y el paso configurados en el sitio.
    """

    site_id: int
    client_id: int | None = None
    start_at: AwareDatetime
    duration_minutes: int = Field(ge=15)
    direction: Literal["inbound", "outbound"] = "inbound"
    references: list[ReferenceIn] = Field(min_length=1)
    notify_emails: list[str] = Field(default_factory=list)
    notes: str | None = None
    carrier: str | None = None
    vehicle_type: VehicleTypeCode | None = None
    container_or_trailer: str | None = None
    plate: str | None = None
    driver_name: str | None = None
    driver_phone: str | None = None
    receiving_type: Literal["normal", "return"]
    material_type: Literal["pallets", "cartons"] | None = None
    expected_pallets: int | None = Field(default=None, ge=0)
    expected_cartons: int | None = Field(default=None, ge=0)


class AppointmentCreatedOut(BaseModel):
    number: str
    status: str
    start_at: datetime
    end_at: datetime
    site_id: int
    client_id: int
    suggested_dock_id: int | None
    version: int
    site_timezone: str

    @classmethod
    def from_result(cls, result: CreateAppointmentResult) -> AppointmentCreatedOut:
        return cls(
            number=result.number,
            status=result.status.value,
            start_at=result.start_at,
            end_at=result.end_at,
            site_id=result.site_id,
            client_id=result.client_id,
            suggested_dock_id=result.suggested_dock_id,
            version=result.version,
            site_timezone=result.site_timezone,
        )


class BoardAppointmentOut(BaseModel):
    number: str
    status: str
    start_at: datetime
    end_at: datetime
    suggested_dock_id: int | None
    dock_id: int | None
    client_id: int
    client_shortname: str
    client_name: str
    references: list[dict[str, str]]
    reschedule_count: int
    arrived_late: bool
    arrived_at: datetime | None
    docked_at: datetime | None
    completed_at: datetime | None
    direction: str
    source: str
    receiving_type: str
    material_type: str | None = None
    expected_pallets: int | None = None
    expected_cartons: int | None = None
    plate: str | None = None
    vehicle_type: str | None = None


class DockBoardDockOut(BaseModel):
    id: int
    code: str
    name: str
    direction: str
    is_active: bool
    out_of_service_note: str | None
    live_state: str
    current_number: str | None
    next_number: str | None
    minutes_in_operation: int | None
    appointments: list[BoardAppointmentOut]
    kind: str
    current_appointment: BoardAppointmentOut | None = None


class BoardKpisOut(BaseModel):
    appointments_today: int
    pending_requests: int
    at_dock_now: int
    completed_today: int
    late_count: int
    over_time_count: int


class DockBoardOut(BaseModel):
    site_id: int
    site_timezone: str
    site_late_tolerance_minutes: int
    site_no_show_after_minutes: int
    date: date
    is_today: bool
    window_start_utc: datetime | None
    window_end_utc: datetime | None
    docks: list[DockBoardDockOut]
    request_lane: list[BoardAppointmentOut]
    appointments: list[BoardAppointmentOut]
    kpis: BoardKpisOut
    closure_reason: str | None = None

    @classmethod
    def from_result(cls, result: DockBoardResult) -> DockBoardOut:
        def appt(row) -> BoardAppointmentOut:
            return BoardAppointmentOut(
                number=row.number,
                status=row.status.value,
                start_at=row.start_at,
                end_at=row.end_at,
                suggested_dock_id=row.suggested_dock_id,
                dock_id=row.dock_id,
                client_id=row.client_id,
                client_shortname=row.client_shortname,
                client_name=row.client_name,
                references=[
                    {"type": ref.ref_type.value, "value": ref.ref_value}
                    for ref in row.references
                ],
                reschedule_count=row.reschedule_count,
                arrived_late=row.arrived_late,
                arrived_at=row.arrived_at,
                docked_at=row.docked_at,
                completed_at=row.completed_at,
                direction=row.direction.value,
                source=row.source.value,
                receiving_type=row.receiving_type.value,
                material_type=(
                    None if row.material_type is None else row.material_type.value
                ),
                expected_pallets=row.expected_pallets,
                expected_cartons=row.expected_cartons,
                plate=row.plate,
                vehicle_type=row.vehicle_type,
            )

        return cls(
            site_id=result.site_id,
            site_timezone=result.site_timezone,
            site_late_tolerance_minutes=result.site_late_tolerance_minutes,
            site_no_show_after_minutes=result.site_no_show_after_minutes,
            date=result.day,
            is_today=result.is_today,
            window_start_utc=result.window_start_utc,
            window_end_utc=result.window_end_utc,
            docks=[
                DockBoardDockOut(
                    id=dock.id,
                    code=dock.code,
                    name=dock.name,
                    direction=dock.direction.value,
                    is_active=dock.is_active,
                    out_of_service_note=dock.out_of_service_note,
                    live_state=dock.live_state.value,
                    current_number=dock.current_number,
                    next_number=dock.next_number,
                    minutes_in_operation=dock.minutes_in_operation,
                    appointments=[appt(row) for row in dock.appointments],
                    kind=dock.kind.value,
                    current_appointment=(
                        None
                        if dock.current_appointment is None
                        else appt(dock.current_appointment)
                    ),
                )
                for dock in result.docks
            ],
            request_lane=[appt(row) for row in result.request_lane],
            appointments=[appt(row) for row in result.appointments],
            kpis=BoardKpisOut(
                appointments_today=result.kpis.appointments_today,
                pending_requests=result.kpis.pending_requests,
                at_dock_now=result.kpis.at_dock_now,
                completed_today=result.kpis.completed_today,
                late_count=result.kpis.late_count,
                over_time_count=result.kpis.over_time_count,
            ),
            closure_reason=result.closure_reason,
        )


class AvailableSlotOut(BaseModel):
    start_at: datetime
    duration_minutes: int
    dock_ids: list[int]

    @classmethod
    def from_view(cls, view: AvailableStartView) -> AvailableSlotOut:
        return cls(
            start_at=view.start_utc,
            duration_minutes=view.duration_minutes,
            dock_ids=list(view.dock_ids),
        )


class AppointmentDetailOut(BaseModel):
    number: str
    status: str
    site_id: int
    client_id: int
    client_shortname: str
    client_name: str
    direction: str
    start_at: datetime
    end_at: datetime
    suggested_dock_id: int | None
    dock_id: int | None
    references: list[dict[str, str]]
    notify_emails: list[str]
    notes: str | None
    carrier: str | None
    vehicle_type: str | None
    container_or_trailer: str | None
    plate: str | None
    driver_name: str | None
    driver_phone: str | None
    expected_pallets: int | None
    expected_cartons: int | None
    receiving_type: str
    material_type: str | None
    source: str
    source_ref: str | None
    arrived_late: bool
    arrived_at: datetime | None
    docked_at: datetime | None
    completed_at: datetime | None
    captured_plate: str | None
    plate_confidence: float | None
    reschedule_count: int
    version: int
    status_history: list[dict[str, object | None]]
    schedule_history: list[dict[str, object | None]]
    state_durations: list[dict[str, object | None]]
    allowed_actions: list[str]
    site_timezone: str
    site_late_tolerance_minutes: int
    site_no_show_after_minutes: int
    revert_to: str | None = None

    @classmethod
    def from_result(cls, result: AppointmentDetailResult) -> AppointmentDetailOut:
        detail = result.detail
        return cls(
            number=detail.number,
            status=detail.status.value,
            site_id=detail.site_id,
            client_id=detail.client_id,
            client_shortname=detail.client_shortname,
            client_name=detail.client_name,
            direction=detail.direction.value,
            start_at=detail.start_at,
            end_at=detail.end_at,
            suggested_dock_id=detail.suggested_dock_id,
            dock_id=detail.dock_id,
            references=[
                {"type": ref.ref_type.value, "value": ref.ref_value}
                for ref in detail.references
            ],
            notify_emails=list(detail.notify_emails),
            notes=detail.notes,
            carrier=detail.carrier,
            vehicle_type=detail.vehicle_type,
            container_or_trailer=detail.container_or_trailer,
            plate=detail.plate,
            driver_name=detail.driver_name,
            driver_phone=detail.driver_phone,
            expected_pallets=detail.expected_pallets,
            expected_cartons=detail.expected_cartons,
            receiving_type=detail.receiving_type.value,
            material_type=(
                None if detail.material_type is None else detail.material_type.value
            ),
            source=detail.source.value,
            source_ref=detail.source_ref,
            arrived_late=detail.arrived_late,
            arrived_at=detail.arrived_at,
            docked_at=detail.docked_at,
            completed_at=detail.completed_at,
            captured_plate=detail.captured_plate,
            plate_confidence=detail.plate_confidence,
            reschedule_count=detail.reschedule_count,
            version=detail.version,
            status_history=[
                {
                    "from_status": None if c.from_status is None else c.from_status.value,
                    "to_status": c.to_status.value,
                    "action": c.action.value,
                    "reason_code": c.reason_code,
                    "comment": c.comment,
                    "occurred_at": c.occurred_at.isoformat(),
                    "actor_kind": c.actor_kind.value,
                    "actor_ref": c.actor_ref,
                    "is_revert": c.is_revert,
                }
                for c in detail.status_history
            ],
            schedule_history=[
                {
                    "previous_start": c.previous_start.isoformat(),
                    "previous_end": c.previous_end.isoformat(),
                    "new_start": c.new_start.isoformat(),
                    "new_end": c.new_end.isoformat(),
                    "previous_suggested_dock_id": c.previous_suggested_dock_id,
                    "reason_code": c.reason_code,
                    "comment": c.comment,
                    "occurred_at": c.occurred_at.isoformat(),
                    "actor_kind": c.actor_kind.value,
                    "actor_ref": c.actor_ref,
                }
                for c in detail.schedule_history
            ],
            state_durations=[
                {
                    "status": d.status.value,
                    "entered_at": d.entered_at.isoformat(),
                    "left_at": None if d.left_at is None else d.left_at.isoformat(),
                    "minutes": d.minutes,
                }
                for d in result.state_durations
            ],
            allowed_actions=list(result.allowed_actions),
            site_timezone=result.site_timezone,
            site_late_tolerance_minutes=result.site_late_tolerance_minutes,
            site_no_show_after_minutes=result.site_no_show_after_minutes,
            revert_to=result.revert_to,
        )


class WeekdayHoursIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    is_working: bool
    opens_at: str | None = None
    closes_at: str | None = None


class UpdateWeeklyHoursIn(BaseModel):
    days: list[WeekdayHoursIn] = Field(min_length=7, max_length=7)
    expected_updated_at: AwareDatetime
    confirm: bool = False


class UpdateTolerancesIn(BaseModel):
    late_tolerance_minutes: int = Field(ge=0)
    no_show_after_minutes: int = Field(ge=0)
    min_appointment_minutes: int = Field(ge=15)
    duration_step_minutes: int = Field(ge=15)
    expected_updated_at: AwareDatetime


class AddClosureIn(BaseModel):
    closed_on: date
    reason: str = Field(min_length=1)
    expected_updated_at: AwareDatetime
    confirm: bool = False


class RemoveClosureIn(BaseModel):
    expected_updated_at: AwareDatetime


class ImportUsHolidaysIn(BaseModel):
    year: int
    dates: list[date]
    expected_updated_at: AwareDatetime
    confirm: bool = False


class CreateDockIn(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    kind: Literal["dock", "ramp"] = "dock"
    direction: Literal["inbound", "outbound", "both"] = "both"
    sort_order: int = 0
    expected_updated_at: AwareDatetime


class UpdateDockIn(BaseModel):
    name: str = Field(min_length=1)
    kind: Literal["dock", "ramp"]
    direction: Literal["inbound", "outbound", "both"]
    sort_order: int
    is_active: bool
    out_of_service_note: str | None = None
    expected_updated_at: AwareDatetime
    confirm: bool = False


class ConfigChangeOut(BaseModel):
    section: str
    occurred_at: datetime
    actor_ref: str


class ClosureOut(BaseModel):
    id: int
    closed_on: date
    reason: str
    source: str
    created_at: datetime | None
    created_by: str | None


class WindowOut(BaseModel):
    weekday: int
    opens_at: str
    closes_at: str


class SiteSettingsOut(BaseModel):
    site_id: int
    site_code: str
    site_name: str
    site_timezone: str
    late_tolerance_minutes: int
    no_show_after_minutes: int
    min_appointment_minutes: int
    duration_step_minutes: int
    updated_at: datetime
    windows: list[WindowOut]
    closures: list[ClosureOut]
    docks: list[DockOut]
    last_changes: dict[str, ConfigChangeOut | None]

    @classmethod
    def from_result(cls, result: SiteSettingsResult) -> SiteSettingsOut:
        assert result.site.updated_at is not None
        last: dict[str, ConfigChangeOut | None] = {}
        for section, change in result.last_changes.items():
            last[section] = (
                None
                if change is None
                else ConfigChangeOut(
                    section=change.section,
                    occurred_at=change.occurred_at,
                    actor_ref=change.actor_ref,
                )
            )
        return cls(
            site_id=result.site.id,
            site_code=result.site.code,
            site_name=result.site.name,
            site_timezone=result.site.timezone,
            late_tolerance_minutes=result.site.late_tolerance_minutes,
            no_show_after_minutes=result.site.no_show_after_minutes,
            min_appointment_minutes=result.site.min_appointment_minutes,
            duration_step_minutes=result.site.duration_step_minutes,
            updated_at=result.site.updated_at,
            windows=[
                WindowOut(
                    weekday=row.weekday,
                    opens_at=row.opens_at.isoformat(timespec="minutes"),
                    closes_at=row.closes_at.isoformat(timespec="minutes"),
                )
                for row in result.windows
            ],
            closures=[
                ClosureOut(
                    id=int(row.id) if row.id is not None else 0,
                    closed_on=row.closed_on,
                    reason=row.reason,
                    source=row.source,
                    created_at=row.created_at,
                    created_by=row.created_by,
                )
                for row in result.closures
            ],
            docks=[DockOut.from_row(row) for row in result.docks],
            last_changes=last,
        )


class UsHolidayPreviewOut(BaseModel):
    observed_on: date
    name: str
    already_exists: bool
    is_past: bool

    @classmethod
    def from_row(cls, row: UsHolidayPreviewRow) -> UsHolidayPreviewOut:
        return cls(
            observed_on=row.observed_on,
            name=row.name,
            already_exists=row.already_exists,
            is_past=row.is_past,
        )


class MeOut(BaseModel):
    is_client: bool
    client_id: int | None = None
    shortname: str | None = None
    name: str | None = None
    enabled_actions: list[str] = Field(default_factory=list)


class AvailableEndOut(BaseModel):
    end_at: datetime


class UpdateDriverIn(BaseModel):
    driver_name: str | None = None
    driver_phone: str | None = None
    plate: str | None = None
    version: int = Field(ge=1)


class ApproveAppointmentIn(BaseModel):
    version: int = Field(ge=1)
    suggested_dock_id: int
    comment: str | None = None


class CheckInAppointmentIn(BaseModel):
    version: int = Field(ge=1)
    observed_plate: str | None = None
    comment: str | None = None


class DockInAppointmentIn(BaseModel):
    version: int = Field(ge=1)
    dock_id: int
    comment: str | None = None


class CompleteAppointmentIn(BaseModel):
    version: int = Field(ge=1)
    comment: str | None = None


class ReasonActionIn(BaseModel):
    version: int = Field(ge=1)
    reason_code: str
    comment: str | None = None


class RescheduleAppointmentIn(BaseModel):
    version: int = Field(ge=1)
    start_at: AwareDatetime
    duration_minutes: int = Field(ge=15)
    reason_code: str
    comment: str | None = None
    suggested_dock_id: int | None = None


class ModifyAppointmentIn(BaseModel):
    version: int = Field(ge=1)
    references: list[ReferenceIn] | None = None
    notify_emails: list[str] | None = None
    notes: str | None = None
    carrier: str | None = None
    vehicle_type: VehicleTypeCode | None = None
    container_or_trailer: str | None = None
    plate: str | None = None
    driver_name: str | None = None
    driver_phone: str | None = None
    quantity: int | None = Field(default=None, ge=0)


class NextReservedOut(BaseModel):
    number: str
    start_at: datetime


class DockOptionOut(BaseModel):
    dock_id: int
    code: str
    kind: str
    direction: str
    is_active: bool
    out_of_service_note: str | None
    can_serve: bool
    available: bool
    busy_with: str | None
    next_reserved: NextReservedOut | None = None


class SettingsSavedOut(BaseModel):
    updated_at: datetime
    inserted: int | None = None

