"""Alcance de privacidad del cliente YMS. Sin HTTP."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from qct.modules.yms.application.dto import (
    AppointmentDetailRow,
    AvailableStartView,
    BoardAppointmentRow,
    ClientRow,
    DockBoardResult,
)
from qct.modules.yms.application.ports import CatalogReadModel
from qct.modules.yms.domain.errors import ClientRequired, YmsError
from qct.modules.yms.domain.history import ScheduleChange, StatusChange


class YmsClientNotConfigured(YmsError):
    """El usuario cliente no tiene fila en yms.client."""

    code = "yms_client_not_configured"


class YmsForbidden(YmsError):
    """Operación no permitida para este actor."""

    code = "yms_forbidden"


@dataclass(frozen=True, slots=True)
class YmsActor:
    user_id: int
    user_type: str
    client_shortname: str | None
    features: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ClientScope:
    is_client: bool
    client_id: int | None
    client: ClientRow | None

    @property
    def hide_docks(self) -> bool:
        return self.is_client


def resolve_client_scope(actor: YmsActor, catalog: CatalogReadModel) -> ClientScope:
    """Resuelve el filtro de cliente. Lanza YmsClientNotConfigured si falta."""
    if (actor.user_type or "").strip().lower() != "client":
        return ClientScope(is_client=False, client_id=None, client=None)

    shortname = (actor.client_shortname or "").strip()
    if not shortname:
        raise YmsClientNotConfigured("yms client not configured for this user")

    client = catalog.client_by_shortname(shortname)
    if client is None or not client.is_active:
        raise YmsClientNotConfigured("yms client not configured for this user")

    return ClientScope(is_client=True, client_id=client.id, client=client)


def force_client_id(scope: ClientScope, requested_client_id: int | None) -> int:
    """El cliente nunca elige client_id; el personal sí."""
    if scope.is_client:
        assert scope.client_id is not None
        return scope.client_id
    if requested_client_id is None:
        raise ClientRequired("client_id is required")
    return requested_client_id


def require_company(scope: ClientScope, *, action: str) -> None:
    if scope.is_client:
        raise YmsForbidden(f"clients cannot {action}")


def redact_board_appointment(row: BoardAppointmentRow) -> BoardAppointmentRow:
    return BoardAppointmentRow(
        number=row.number,
        status=row.status,
        start_at=row.start_at,
        end_at=row.end_at,
        suggested_dock_id=None,
        dock_id=None,
        client_id=row.client_id,
        client_shortname=row.client_shortname,
        client_name=row.client_name,
        references=row.references,
        reschedule_count=row.reschedule_count,
        arrived_late=row.arrived_late,
        arrived_at=row.arrived_at,
        docked_at=row.docked_at,
        completed_at=row.completed_at,
        direction=row.direction,
        source=row.source,
        receiving_type=row.receiving_type,
        material_type=row.material_type,
        expected_pallets=row.expected_pallets,
        expected_cartons=row.expected_cartons,
        # Citas propias del cliente: se conservan. Las ajenas no llegan (filtro SQL).
        plate=row.plate,
        vehicle_type=row.vehicle_type,
    )


def _redact_status_history(changes: tuple[StatusChange, ...]) -> tuple[StatusChange, ...]:
    return tuple(
        replace(change, actor_ref=None, comment=None) for change in changes
    )


def _redact_schedule_history(
    changes: tuple[ScheduleChange, ...],
) -> tuple[ScheduleChange, ...]:
    return tuple(
        replace(
            change,
            previous_suggested_dock_id=None,
            actor_ref=None,
            comment=None,
        )
        for change in changes
    )


def redact_detail(row: AppointmentDetailRow) -> AppointmentDetailRow:
    return AppointmentDetailRow(
        number=row.number,
        status=row.status,
        site_id=row.site_id,
        client_id=row.client_id,
        client_shortname=row.client_shortname,
        client_name=row.client_name,
        direction=row.direction,
        start_at=row.start_at,
        end_at=row.end_at,
        suggested_dock_id=None,
        dock_id=None,
        references=row.references,
        notify_emails=row.notify_emails,
        notes=row.notes,
        carrier=row.carrier,
        vehicle_type=row.vehicle_type,
        container_or_trailer=row.container_or_trailer,
        plate=row.plate,
        driver_name=row.driver_name,
        driver_phone=row.driver_phone,
        expected_pallets=row.expected_pallets,
        expected_cartons=row.expected_cartons,
        source=row.source,
        source_ref=row.source_ref,
        arrived_late=row.arrived_late,
        arrived_at=row.arrived_at,
        docked_at=row.docked_at,
        completed_at=row.completed_at,
        captured_plate=row.captured_plate,
        plate_confidence=row.plate_confidence,
        reschedule_count=row.reschedule_count,
        version=row.version,
        status_history=_redact_status_history(row.status_history),
        schedule_history=_redact_schedule_history(row.schedule_history),
        receiving_type=row.receiving_type,
        material_type=row.material_type,
    )


def redact_board_for_client(board: DockBoardResult) -> DockBoardResult:
    return DockBoardResult(
        site_id=board.site_id,
        site_timezone=board.site_timezone,
        site_late_tolerance_minutes=board.site_late_tolerance_minutes,
        site_no_show_after_minutes=board.site_no_show_after_minutes,
        day=board.day,
        is_today=board.is_today,
        window_start_utc=board.window_start_utc,
        window_end_utc=board.window_end_utc,
        docks=(),
        request_lane=tuple(redact_board_appointment(row) for row in board.request_lane),
        appointments=tuple(redact_board_appointment(row) for row in board.appointments),
        kpis=board.kpis,
        closure_reason=board.closure_reason,
    )


def redact_slots_for_client(
    slots: tuple[AvailableStartView, ...],
) -> tuple[AvailableStartView, ...]:
    return tuple(
        AvailableStartView(
            start_utc=item.start_utc,
            duration_minutes=item.duration_minutes,
            dock_ids=(),
        )
        for item in slots
        if item.dock_ids
    )
