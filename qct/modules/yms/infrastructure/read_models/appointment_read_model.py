"""Consultas de agenda y detalle de citas YMS."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY, BIGINT

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.dto import AppointmentDetailRow, BoardAppointmentRow
from qct.modules.yms.domain.appointment import (
    AppointmentReference,
    AppointmentSource,
    ReferenceType,
)
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.history import ActorKind, ScheduleChange, StatusChange
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus

_BOARD_SELECT = """
    SELECT
        a.number, a.status, a.start_at, a.end_at,
        a.suggested_dock_id, a.dock_id,
        a.client_id, c.shortname AS client_shortname, c.name AS client_name,
        a.reschedule_count, a.arrived_late, a.arrived_at, a.docked_at, a.completed_at,
        a.direction, a.source, a.receiving_type, a.material_type,
        a.expected_pallets, a.expected_cartons, a.plate, a.vehicle_type,
        a.id AS appointment_id
    FROM yms.appointment a
    JOIN yms.client c ON c.id = a.client_id
"""

_BOARD = text(
    _BOARD_SELECT
    + """
    WHERE a.deleted_at IS NULL
      AND a.site_id = :site_id
      AND a.start_at < :day_end_utc
      AND a.end_at > :day_start_utc
      AND (:client_id IS NULL OR a.client_id = :client_id)
    ORDER BY a.start_at, a.number
    """
)

_LIVE_ON_SITE = text(
    _BOARD_SELECT
    + """
    WHERE a.deleted_at IS NULL
      AND a.site_id = :site_id
      AND (
            a.status IN ('arrived', 'at_dock')
            OR (
                a.status = 'confirmed'
                AND a.start_at <= :now
                AND a.end_at > :now
            )
            OR (
                a.status = 'confirmed'
                AND a.start_at > :now
                AND a.start_at < :now + interval '24 hours'
            )
      )
    ORDER BY a.start_at, a.number
    """
)

_DETAIL = text(
    """
    SELECT
        a.number, a.status, a.site_id, a.client_id,
        c.shortname AS client_shortname, c.name AS client_name,
        a.direction, a.start_at, a.end_at, a.suggested_dock_id, a.dock_id,
        a.notify_emails, a.notes, a.carrier, a.vehicle_type, a.container_or_trailer,
        a.plate, a.driver_name, a.driver_phone, a.expected_pallets, a.expected_cartons,
        a.receiving_type, a.material_type,
        a.source, a.source_ref, a.arrived_late, a.arrived_at, a.docked_at, a.completed_at,
        a.captured_plate, a.plate_confidence, a.reschedule_count, a.version,
        a.id AS appointment_id
    FROM yms.appointment a
    JOIN yms.client c ON c.id = a.client_id
    WHERE a.deleted_at IS NULL
      AND a.number = :number
      AND (:client_id IS NULL OR a.client_id = :client_id)
    """
)

_REFS = text(
    """
    SELECT ref_type, ref_value
    FROM yms.appointment_reference
    WHERE appointment_id = :appointment_id
    ORDER BY id
    """
)

_REFS_BY_IDS = text(
    """
    SELECT appointment_id, ref_type, ref_value
    FROM yms.appointment_reference
    WHERE appointment_id = ANY(:ids)
    ORDER BY appointment_id, id
    """
).bindparams(bindparam("ids", type_=ARRAY(BIGINT)))

_STATUS_LOG = text(
    """
    SELECT
        from_status, to_status, action, reason_code, comment,
        occurred_at, actor_kind, actor_ref, is_revert
    FROM yms.appointment_status_log
    WHERE appointment_id = :appointment_id
    ORDER BY occurred_at, id
    """
)

_SCHEDULE_LOG = text(
    """
    SELECT
        previous_start, previous_end, new_start, new_end,
        previous_suggested_dock_id, reason_code, comment,
        occurred_at, actor_kind, actor_ref
    FROM yms.appointment_schedule_change
    WHERE appointment_id = :appointment_id
    ORDER BY occurred_at, id
    """
)


def _material(value: object) -> MaterialType | None:
    return None if value is None else MaterialType(str(value))


class SqlAppointmentReadModel:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def board(
        self,
        site_id: int,
        day_start_utc: datetime,
        day_end_utc: datetime,
        client_id: int | None,
    ) -> tuple[BoardAppointmentRow, ...]:
        rows = self._uow.connection.execute(
            _BOARD,
            {
                "site_id": site_id,
                "day_start_utc": day_start_utc,
                "day_end_utc": day_end_utc,
                "client_id": client_id,
            },
        ).all()
        return self._rows_with_refs(rows)

    def live_on_site(
        self, site_id: int, now: datetime
    ) -> tuple[BoardAppointmentRow, ...]:
        rows = self._uow.connection.execute(
            _LIVE_ON_SITE,
            {"site_id": site_id, "now": now.astimezone(timezone.utc)},
        ).all()
        return self._rows_with_refs(rows)

    def _rows_with_refs(self, rows: list[object]) -> tuple[BoardAppointmentRow, ...]:
        ids = [int(row.appointment_id) for row in rows]
        refs_by_id: dict[int, list[AppointmentReference]] = defaultdict(list)
        if ids:
            ref_rows = self._uow.connection.execute(_REFS_BY_IDS, {"ids": ids}).all()
            for ref in ref_rows:
                refs_by_id[int(ref.appointment_id)].append(
                    AppointmentReference(ReferenceType(ref.ref_type), str(ref.ref_value))
                )
        return tuple(
            BoardAppointmentRow(
                number=str(row.number),
                status=AppointmentStatus(row.status),
                start_at=row.start_at.astimezone(timezone.utc),
                end_at=row.end_at.astimezone(timezone.utc),
                suggested_dock_id=row.suggested_dock_id,
                dock_id=row.dock_id,
                client_id=int(row.client_id),
                client_shortname=str(row.client_shortname),
                client_name=str(row.client_name),
                references=tuple(refs_by_id.get(int(row.appointment_id), ())),
                reschedule_count=int(row.reschedule_count),
                arrived_late=bool(row.arrived_late),
                arrived_at=row.arrived_at,
                docked_at=row.docked_at,
                completed_at=row.completed_at,
                direction=Direction(row.direction),
                source=AppointmentSource(row.source),
                receiving_type=ReceivingType(row.receiving_type),
                material_type=_material(row.material_type),
                expected_pallets=row.expected_pallets,
                expected_cartons=row.expected_cartons,
                plate=None if row.plate is None else str(row.plate),
                vehicle_type=None if row.vehicle_type is None else str(row.vehicle_type),
            )
            for row in rows
        )

    def detail(self, number: str, client_id: int | None) -> AppointmentDetailRow | None:
        row = self._uow.connection.execute(
            _DETAIL, {"number": number, "client_id": client_id}
        ).first()
        if row is None:
            return None
        refs = self._uow.connection.execute(
            _REFS, {"appointment_id": row.appointment_id}
        ).all()
        status_rows = self._uow.connection.execute(
            _STATUS_LOG, {"appointment_id": row.appointment_id}
        ).all()
        schedule_rows = self._uow.connection.execute(
            _SCHEDULE_LOG, {"appointment_id": row.appointment_id}
        ).all()
        return AppointmentDetailRow(
            number=str(row.number),
            status=AppointmentStatus(row.status),
            site_id=int(row.site_id),
            client_id=int(row.client_id),
            client_shortname=str(row.client_shortname),
            client_name=str(row.client_name),
            direction=Direction(row.direction),
            start_at=row.start_at.astimezone(timezone.utc),
            end_at=row.end_at.astimezone(timezone.utc),
            suggested_dock_id=row.suggested_dock_id,
            dock_id=row.dock_id,
            references=tuple(
                AppointmentReference(ReferenceType(r.ref_type), str(r.ref_value))
                for r in refs
            ),
            notify_emails=tuple(row.notify_emails or ()),
            notes=row.notes,
            carrier=row.carrier,
            vehicle_type=row.vehicle_type,
            container_or_trailer=row.container_or_trailer,
            plate=row.plate,
            driver_name=row.driver_name,
            driver_phone=row.driver_phone,
            expected_pallets=row.expected_pallets,
            expected_cartons=row.expected_cartons,
            receiving_type=ReceivingType(row.receiving_type),
            material_type=_material(row.material_type),
            source=AppointmentSource(row.source),
            source_ref=row.source_ref,
            arrived_late=bool(row.arrived_late),
            arrived_at=row.arrived_at,
            docked_at=row.docked_at,
            completed_at=row.completed_at,
            captured_plate=row.captured_plate,
            plate_confidence=(
                None if row.plate_confidence is None else float(row.plate_confidence)
            ),
            reschedule_count=int(row.reschedule_count),
            version=int(row.version),
            status_history=tuple(
                StatusChange(
                    from_status=(
                        None if s.from_status is None else AppointmentStatus(s.from_status)
                    ),
                    to_status=AppointmentStatus(s.to_status),
                    action=AppointmentAction(s.action),
                    reason_code=s.reason_code,
                    comment=s.comment,
                    occurred_at=s.occurred_at.astimezone(timezone.utc),
                    actor_kind=ActorKind(s.actor_kind),
                    actor_ref=s.actor_ref,
                    is_revert=bool(s.is_revert),
                )
                for s in status_rows
            ),
            schedule_history=tuple(
                ScheduleChange(
                    previous_start=s.previous_start.astimezone(timezone.utc),
                    previous_end=s.previous_end.astimezone(timezone.utc),
                    new_start=s.new_start.astimezone(timezone.utc),
                    new_end=s.new_end.astimezone(timezone.utc),
                    previous_suggested_dock_id=s.previous_suggested_dock_id,
                    reason_code=str(s.reason_code),
                    comment=s.comment,
                    occurred_at=s.occurred_at.astimezone(timezone.utc),
                    actor_kind=ActorKind(s.actor_kind),
                    actor_ref=s.actor_ref,
                )
                for s in schedule_rows
            ),
        )
