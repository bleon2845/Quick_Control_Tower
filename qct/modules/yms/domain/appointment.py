"""Cita YMS: identidad estable y máquina de estados."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Sequence

from qct.modules.yms.domain.contact import merge_recipients
from qct.modules.yms.domain.dock import Direction, Dock
from qct.modules.yms.domain.errors import (
    DirectionNotEnabled,
    DockNotAvailable,
    InvalidSlot,
    InvalidTimeline,
    InvalidTransition,
    NothingToRevert,
    ReasonRequired,
)
from qct.modules.yms.domain.history import ActorKind, ScheduleChange, StatusChange, revert_target
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import (
    AppointmentAction,
    AppointmentStatus,
    REASON_REQUIRED_ACTIONS,
    next_status,
)

LATE_TOLERANCE_MINUTES = 15
NO_SHOW_AFTER_MINUTES = 30


class AppointmentSource(str, Enum):
    MANUAL = "manual"
    FILE = "file"
    EMAIL_AGENT = "email_agent"
    CLIENT_PORTAL = "client_portal"
    MINTSOFT = "mintsoft"


class _UnsetType:
    __slots__ = ()

    def __repr__(self) -> str:
        return "UNSET"


UNSET = _UnsetType()


class ReferenceType(str, Enum):
    ASN = "asn"
    PO = "po"
    BL = "bl"
    BOOKING = "booking"
    CONTAINER = "container"


@dataclass(frozen=True, slots=True)
class AppointmentReference:
    ref_type: ReferenceType
    ref_value: str

    def __post_init__(self) -> None:
        value = self.ref_value.strip()
        if not value:
            raise ValueError("ref_value must not be empty")
        object.__setattr__(self, "ref_value", value)


def _normalize_references(
    references: tuple[AppointmentReference, ...],
) -> tuple[AppointmentReference, ...]:
    seen: set[tuple[ReferenceType, str]] = set()
    result: list[AppointmentReference] = []
    for ref in references:
        key = (ref.ref_type, ref.ref_value.casefold())
        if key in seen:
            continue
        seen.add(key)
        result.append(ref)
    return tuple(result)


def _normalize_emails(emails: tuple[str, ...]) -> tuple[str, ...]:
    return merge_recipients(emails)


@dataclass(frozen=True, slots=True)
class Appointment:
    number: str
    site_id: int
    client_id: int
    direction: Direction
    status: AppointmentStatus
    slot: Slot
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
    last_event_at: datetime

    def operation_minutes(self, *, now: datetime) -> int | None:
        """Minutos en muelle hasta completed_at o hasta now."""
        if self.docked_at is None:
            return None
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        end = self.completed_at if self.completed_at is not None else now.astimezone(timezone.utc)
        start = self.docked_at.astimezone(timezone.utc)
        return max(0, int((end - start).total_seconds() // 60))

    @classmethod
    def request(
        cls,
        *,
        number: str,
        site_id: int,
        client_id: int,
        slot: Slot,
        references: tuple[AppointmentReference, ...] = (),
        notify_emails: tuple[str, ...] = (),
        notes: str | None = None,
        carrier: str | None = None,
        vehicle_type: str | None = None,
        container_or_trailer: str | None = None,
        plate: str | None = None,
        driver_name: str | None = None,
        driver_phone: str | None = None,
        expected_pallets: int | None = None,
        expected_cartons: int | None = None,
        source: AppointmentSource = AppointmentSource.MANUAL,
        source_ref: str | None = None,
        direction: Direction = Direction.INBOUND,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
    ) -> tuple[Appointment, StatusChange]:
        _require_inbound(direction)
        at_utc = _as_utc(at)
        appointment = cls(
            number=number,
            site_id=site_id,
            client_id=client_id,
            direction=direction,
            status=AppointmentStatus.REQUESTED,
            slot=slot,
            suggested_dock_id=None,
            dock_id=None,
            references=_normalize_references(references),
            notify_emails=_normalize_emails(notify_emails),
            notes=notes,
            carrier=carrier,
            vehicle_type=vehicle_type,
            container_or_trailer=container_or_trailer,
            plate=plate,
            driver_name=driver_name,
            driver_phone=driver_phone,
            expected_pallets=expected_pallets,
            expected_cartons=expected_cartons,
            source=source,
            source_ref=source_ref,
            arrived_late=False,
            arrived_at=None,
            docked_at=None,
            completed_at=None,
            captured_plate=None,
            plate_confidence=None,
            reschedule_count=0,
            version=1,
            last_event_at=at_utc,
        )
        return appointment, StatusChange(
            from_status=None,
            to_status=AppointmentStatus.REQUESTED,
            action=AppointmentAction.CREATE,
            reason_code=None,
            comment="request created",
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            is_revert=False,
        )

    @classmethod
    def create_confirmed(
        cls,
        *,
        number: str,
        site_id: int,
        client_id: int,
        slot: Slot,
        suggested_dock_id: int,
        references: tuple[AppointmentReference, ...] = (),
        notify_emails: tuple[str, ...] = (),
        notes: str | None = None,
        carrier: str | None = None,
        vehicle_type: str | None = None,
        container_or_trailer: str | None = None,
        plate: str | None = None,
        driver_name: str | None = None,
        driver_phone: str | None = None,
        expected_pallets: int | None = None,
        expected_cartons: int | None = None,
        source: AppointmentSource = AppointmentSource.MANUAL,
        source_ref: str | None = None,
        direction: Direction = Direction.INBOUND,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
    ) -> tuple[Appointment, StatusChange]:
        _require_inbound(direction)
        at_utc = _as_utc(at)
        appointment = cls(
            number=number,
            site_id=site_id,
            client_id=client_id,
            direction=direction,
            status=AppointmentStatus.CONFIRMED,
            slot=slot,
            suggested_dock_id=suggested_dock_id,
            dock_id=None,
            references=_normalize_references(references),
            notify_emails=_normalize_emails(notify_emails),
            notes=notes,
            carrier=carrier,
            vehicle_type=vehicle_type,
            container_or_trailer=container_or_trailer,
            plate=plate,
            driver_name=driver_name,
            driver_phone=driver_phone,
            expected_pallets=expected_pallets,
            expected_cartons=expected_cartons,
            source=source,
            source_ref=source_ref,
            arrived_late=False,
            arrived_at=None,
            docked_at=None,
            completed_at=None,
            captured_plate=None,
            plate_confidence=None,
            reschedule_count=0,
            version=1,
            last_event_at=at_utc,
        )
        return appointment, StatusChange(
            from_status=None,
            to_status=AppointmentStatus.CONFIRMED,
            action=AppointmentAction.CREATE,
            reason_code=None,
            comment="confirmed appointment created",
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            is_revert=False,
        )

    def confirm(
        self,
        *,
        suggested_dock_id: int,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        reason_code: str | None = None,
        comment: str | None = None,
    ) -> tuple[Appointment, StatusChange]:
        return self._transition(
            AppointmentAction.CONFIRM,
            at=at,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
            suggested_dock_id=suggested_dock_id,
        )

    def reject(
        self,
        *,
        reason_code: str,
        comment: str | None,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
    ) -> tuple[Appointment, StatusChange]:
        return self._transition(
            AppointmentAction.REJECT,
            at=at,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
        )

    def modify(
        self,
        *,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        references: tuple[AppointmentReference, ...] | _UnsetType = UNSET,
        notify_emails: tuple[str, ...] | _UnsetType = UNSET,
        notes: str | None | _UnsetType = UNSET,
        carrier: str | None | _UnsetType = UNSET,
        vehicle_type: str | None | _UnsetType = UNSET,
        container_or_trailer: str | None | _UnsetType = UNSET,
        plate: str | None | _UnsetType = UNSET,
        driver_name: str | None | _UnsetType = UNSET,
        driver_phone: str | None | _UnsetType = UNSET,
        expected_pallets: int | None | _UnsetType = UNSET,
        expected_cartons: int | None | _UnsetType = UNSET,
        comment: str | None = None,
    ) -> tuple[Appointment, StatusChange]:
        next_status(self.status, AppointmentAction.MODIFY)
        at_utc = self._ensure_timeline(at)
        next_references = self.references
        if references is not UNSET:
            next_references = _normalize_references(references)  # type: ignore[arg-type]
        next_emails = self.notify_emails
        if notify_emails is not UNSET:
            next_emails = _normalize_emails(notify_emails)  # type: ignore[arg-type]
        updated = replace(
            self,
            references=next_references,
            notify_emails=next_emails,
            notes=self.notes if notes is UNSET else notes,  # type: ignore[arg-type]
            carrier=self.carrier if carrier is UNSET else carrier,  # type: ignore[arg-type]
            vehicle_type=self.vehicle_type if vehicle_type is UNSET else vehicle_type,  # type: ignore[arg-type]
            container_or_trailer=(
                self.container_or_trailer
                if container_or_trailer is UNSET
                else container_or_trailer  # type: ignore[arg-type]
            ),
            plate=self.plate if plate is UNSET else plate,  # type: ignore[arg-type]
            driver_name=self.driver_name if driver_name is UNSET else driver_name,  # type: ignore[arg-type]
            driver_phone=self.driver_phone if driver_phone is UNSET else driver_phone,  # type: ignore[arg-type]
            expected_pallets=(
                self.expected_pallets if expected_pallets is UNSET else expected_pallets  # type: ignore[arg-type]
            ),
            expected_cartons=(
                self.expected_cartons if expected_cartons is UNSET else expected_cartons  # type: ignore[arg-type]
            ),
            version=self.version + 1,
            last_event_at=at_utc,
        )
        change = StatusChange(
            from_status=self.status,
            to_status=self.status,
            action=AppointmentAction.MODIFY,
            reason_code=None,
            comment=comment,
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            is_revert=False,
        )
        return updated, change

    def reschedule(
        self,
        *,
        new_slot: Slot,
        reason_code: str,
        comment: str | None,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        suggested_dock_id: int | None = None,
    ) -> tuple[Appointment, StatusChange, ScheduleChange]:
        _require_reason(AppointmentAction.RESCHEDULE, reason_code)
        next_status(self.status, AppointmentAction.RESCHEDULE)
        if new_slot.start_utc == self.slot.start_utc and new_slot.end_utc == self.slot.end_utc:
            raise InvalidSlot("reschedule requires a different slot")
        at_utc = self._ensure_timeline(at)
        previous_suggested = self.suggested_dock_id
        updated = replace(
            self,
            slot=new_slot,
            suggested_dock_id=(
                previous_suggested if suggested_dock_id is None else suggested_dock_id
            ),
            reschedule_count=self.reschedule_count + 1,
            version=self.version + 1,
            last_event_at=at_utc,
        )
        change = StatusChange(
            from_status=self.status,
            to_status=self.status,
            action=AppointmentAction.RESCHEDULE,
            reason_code=reason_code,
            comment=comment,
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            is_revert=False,
        )
        schedule = ScheduleChange(
            previous_start=self.slot.start_utc,
            previous_end=self.slot.end_utc,
            new_start=new_slot.start_utc,
            new_end=new_slot.end_utc,
            previous_suggested_dock_id=previous_suggested,
            reason_code=reason_code,
            comment=comment,
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
        )
        return updated, change, schedule

    def cancel(
        self,
        *,
        reason_code: str,
        comment: str | None,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
    ) -> tuple[Appointment, StatusChange]:
        return self._transition(
            AppointmentAction.CANCEL,
            at=at,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
        )

    def mark_no_show(
        self,
        *,
        reason_code: str,
        comment: str | None,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        no_show_after_minutes: int = NO_SHOW_AFTER_MINUTES,
    ) -> tuple[Appointment, StatusChange]:
        at_utc = _as_utc(at)
        earliest = self.slot.start_utc + timedelta(minutes=no_show_after_minutes)
        if at_utc < earliest:
            raise InvalidTransition(
                f"no-show allowed only after {no_show_after_minutes} minutes from start"
            )
        return self._transition(
            AppointmentAction.MARK_NO_SHOW,
            at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
        )

    def check_in(
        self,
        *,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        late_tolerance_minutes: int = LATE_TOLERANCE_MINUTES,
        captured_plate: str | None = None,
        plate_confidence: float | None = None,
        reason_code: str | None = None,
        comment: str | None = None,
    ) -> tuple[Appointment, StatusChange]:
        at_utc = _as_utc(at)
        late_after = self.slot.start_utc + timedelta(minutes=late_tolerance_minutes)
        arrived_late = at_utc > late_after
        return self._transition(
            AppointmentAction.CHECK_IN,
            at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
            arrived_at=at_utc,
            arrived_late=arrived_late,
            captured_plate=captured_plate,
            plate_confidence=plate_confidence,
        )

    def dock_in(
        self,
        *,
        dock: Dock,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        reason_code: str | None = None,
        comment: str | None = None,
    ) -> tuple[Appointment, StatusChange]:
        if dock.site_id != self.site_id or not dock.can_serve(self.direction):
            raise DockNotAvailable("dock cannot serve this appointment")
        at_utc = _as_utc(at)
        return self._transition(
            AppointmentAction.DOCK_IN,
            at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
            dock_id=dock.id,
            docked_at=at_utc,
        )

    def complete(
        self,
        *,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        reason_code: str | None = None,
        comment: str | None = None,
    ) -> tuple[Appointment, StatusChange]:
        at_utc = _as_utc(at)
        return self._transition(
            AppointmentAction.COMPLETE,
            at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            reason_code=reason_code,
            comment=comment,
            completed_at=at_utc,
        )

    def revert(
        self,
        changes: Sequence[StatusChange],
        *,
        reason_code: str,
        comment: str | None,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
    ) -> tuple[Appointment, StatusChange]:
        _require_reason(AppointmentAction.REVERT, reason_code)
        target_change = revert_target(self.status, changes)
        if target_change is None or target_change.from_status is None:
            raise NothingToRevert("nothing to revert")
        at_utc = self._ensure_timeline(at)
        target = target_change.from_status
        cleared = self._cleared_for_revert(target)
        updated = replace(
            cleared,
            status=target,
            version=self.version + 1,
            last_event_at=at_utc,
        )
        change = StatusChange(
            from_status=self.status,
            to_status=target,
            action=AppointmentAction.REVERT,
            reason_code=reason_code,
            comment=comment,
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            is_revert=True,
        )
        return updated, change

    def _cleared_for_revert(self, target: AppointmentStatus) -> Appointment:
        """Limpia los datos del paso deshecho según el estado al que se vuelve."""
        if self.status is AppointmentStatus.ARRIVED and target is AppointmentStatus.CONFIRMED:
            return replace(
                self,
                arrived_at=None,
                arrived_late=False,
                captured_plate=None,
                plate_confidence=None,
            )
        if self.status is AppointmentStatus.AT_DOCK and target is AppointmentStatus.ARRIVED:
            return replace(self, dock_id=None, docked_at=None)
        if self.status is AppointmentStatus.COMPLETED and target is AppointmentStatus.AT_DOCK:
            return replace(self, completed_at=None)
        if self.status is AppointmentStatus.CONFIRMED and target is AppointmentStatus.REQUESTED:
            return replace(self, suggested_dock_id=None)
        if self.status in (
            AppointmentStatus.REJECTED,
            AppointmentStatus.CANCELLED,
            AppointmentStatus.NO_SHOW,
        ):
            return self
        return self

    def _transition(
        self,
        action: AppointmentAction,
        *,
        at: datetime,
        actor_kind: ActorKind,
        actor_ref: str | None,
        reason_code: str | None,
        comment: str | None,
        **fields: object,
    ) -> tuple[Appointment, StatusChange]:
        if action in REASON_REQUIRED_ACTIONS:
            _require_reason(action, reason_code)
        new_status = next_status(self.status, action)
        at_utc = self._ensure_timeline(at)
        updated = replace(
            self,
            status=new_status,
            version=self.version + 1,
            last_event_at=at_utc,
            **fields,  # type: ignore[arg-type]
        )
        change = StatusChange(
            from_status=self.status,
            to_status=new_status,
            action=action,
            reason_code=reason_code,
            comment=comment,
            occurred_at=at_utc,
            actor_kind=actor_kind,
            actor_ref=actor_ref,
            is_revert=False,
        )
        return updated, change

    def _ensure_timeline(self, at: datetime) -> datetime:
        at_utc = _as_utc(at)
        if at_utc < self.last_event_at:
            raise InvalidTimeline("event time is before the last appointment event")
        return at_utc


def _require_inbound(direction: Direction) -> None:
    if direction is not Direction.INBOUND:
        raise DirectionNotEnabled("only inbound appointments are enabled")


def _require_reason(action: AppointmentAction, reason_code: str | None) -> None:
    if not reason_code or not str(reason_code).strip():
        raise ReasonRequired(f"{action.value} requires a reason_code")


def _as_utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        raise InvalidTimeline("event time must be timezone-aware UTC")
    return moment.astimezone(timezone.utc)
