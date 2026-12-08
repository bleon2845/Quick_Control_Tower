"""SQL de escritura de citas YMS.

El año del número lo pasa quien llama a ``next_number``: debe ser el año local
en America/New_York del momento de creación.
"""

from __future__ import annotations

from datetime import timezone

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY, BIGINT

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.domain.appointment import (
    Appointment,
    AppointmentReference,
    AppointmentSource,
    ReferenceType,
)
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    DockNotAvailable,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.history import ActorKind, ScheduleChange, StatusChange
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus

_NEXT_NUMBER = text(
    """
    INSERT INTO yms.appointment_number_counter (year, last_value)
    VALUES (:year, 1)
    ON CONFLICT (year) DO UPDATE
        SET last_value = yms.appointment_number_counter.last_value + 1
    RETURNING last_value
    """
)

_INSERT_APPOINTMENT = text(
    """
    INSERT INTO yms.appointment (
        number, site_id, client_id, direction, status,
        start_at, end_at, suggested_dock_id, dock_id, notify_emails,
        notes, carrier, vehicle_type, container_or_trailer, plate,
        driver_name, driver_phone, expected_pallets, expected_cartons,
        receiving_type, material_type,
        source, source_ref, arrived_late, arrived_at, docked_at, completed_at,
        captured_plate, plate_confidence, reschedule_count, version, last_event_at,
        created_by, updated_by
    ) VALUES (
        :number, :site_id, :client_id, :direction, :status,
        :start_at, :end_at, :suggested_dock_id, :dock_id, :notify_emails,
        :notes, :carrier, :vehicle_type, :container_or_trailer, :plate,
        :driver_name, :driver_phone, :expected_pallets, :expected_cartons,
        :receiving_type, :material_type,
        :source, :source_ref, :arrived_late, :arrived_at, :docked_at, :completed_at,
        :captured_plate, :plate_confidence, :reschedule_count, :version, :last_event_at,
        :created_by, :updated_by
    )
    RETURNING id
    """
)

_INSERT_REFERENCE = text(
    """
    INSERT INTO yms.appointment_reference (appointment_id, ref_type, ref_value)
    VALUES (:appointment_id, :ref_type, :ref_value)
    """
)

_INSERT_STATUS_LOG = text(
    """
    INSERT INTO yms.appointment_status_log (
        appointment_id, from_status, to_status, action, reason_code, comment,
        occurred_at, actor_kind, actor_ref, is_revert
    ) VALUES (
        :appointment_id, :from_status, :to_status, :action, :reason_code, :comment,
        :occurred_at, :actor_kind, :actor_ref, :is_revert
    )
    """
)

_INSERT_SCHEDULE = text(
    """
    INSERT INTO yms.appointment_schedule_change (
        appointment_id, previous_start, previous_end, new_start, new_end,
        previous_suggested_dock_id, reason_code, comment, occurred_at,
        actor_kind, actor_ref
    ) VALUES (
        :appointment_id, :previous_start, :previous_end, :new_start, :new_end,
        :previous_suggested_dock_id, :reason_code, :comment, :occurred_at,
        :actor_kind, :actor_ref
    )
    """
)

_SELECT_APPOINTMENT = text(
    """
    SELECT
        id, number, site_id, client_id, direction, status,
        start_at, end_at, suggested_dock_id, dock_id, notify_emails,
        notes, carrier, vehicle_type, container_or_trailer, plate,
        driver_name, driver_phone, expected_pallets, expected_cartons,
        receiving_type, material_type,
        source, source_ref, arrived_late, arrived_at, docked_at, completed_at,
        captured_plate, plate_confidence, reschedule_count, version, last_event_at
    FROM yms.appointment
    WHERE number = :number
      AND deleted_at IS NULL
    """
)

_SELECT_REFERENCES = text(
    """
    SELECT ref_type, ref_value
    FROM yms.appointment_reference
    WHERE appointment_id = :appointment_id
    ORDER BY id
    """
)

_SELECT_STATUS_LOG = text(
    """
    SELECT
        from_status, to_status, action, reason_code, comment,
        occurred_at, actor_kind, actor_ref, is_revert
    FROM yms.appointment_status_log
    WHERE appointment_id = :appointment_id
    ORDER BY occurred_at, id
    """
)

_UPDATE_APPOINTMENT = text(
    """
    UPDATE yms.appointment SET
        site_id = :site_id,
        client_id = :client_id,
        direction = :direction,
        status = :status,
        start_at = :start_at,
        end_at = :end_at,
        suggested_dock_id = :suggested_dock_id,
        dock_id = :dock_id,
        notify_emails = :notify_emails,
        notes = :notes,
        carrier = :carrier,
        vehicle_type = :vehicle_type,
        container_or_trailer = :container_or_trailer,
        plate = :plate,
        driver_name = :driver_name,
        driver_phone = :driver_phone,
        expected_pallets = :expected_pallets,
        expected_cartons = :expected_cartons,
        receiving_type = :receiving_type,
        material_type = :material_type,
        source = :source,
        source_ref = :source_ref,
        arrived_late = :arrived_late,
        arrived_at = :arrived_at,
        docked_at = :docked_at,
        completed_at = :completed_at,
        captured_plate = :captured_plate,
        plate_confidence = :plate_confidence,
        reschedule_count = :reschedule_count,
        version = :version,
        last_event_at = :last_event_at,
        updated_by = :updated_by,
        updated_at = now()
    WHERE number = :number
      AND version = :expected_version
      AND deleted_at IS NULL
    RETURNING id
    """
)

_DELETE_REFERENCES = text(
    """
    DELETE FROM yms.appointment_reference
    WHERE appointment_id = :appointment_id
    """
)

_LOCK_DOCK = text(
    """
    SELECT id, site_id, code, name, direction, is_active, out_of_service_note, kind
    FROM yms.dock
    WHERE id = :dock_id
      AND site_id = :site_id
    FOR UPDATE
    """
)

_BOOKED_SLOTS_FOR_DOCKS = text(
    """
    SELECT number, status, start_at, end_at,
           COALESCE(dock_id, suggested_dock_id) AS effective_dock_id
    FROM yms.appointment
    WHERE deleted_at IS NULL
      AND status IN ('requested', 'confirmed', 'arrived', 'at_dock')
      AND COALESCE(dock_id, suggested_dock_id) = ANY(:dock_ids)
      AND start_at < :window_end
      AND end_at > :window_start
    ORDER BY start_at, id
    """
).bindparams(bindparam("dock_ids", type_=ARRAY(BIGINT)))

_AT_DOCK_NUMBER = text(
    """
    SELECT number
    FROM yms.appointment
    WHERE deleted_at IS NULL
      AND status = 'at_dock'
      AND dock_id = :dock_id
    ORDER BY docked_at NULLS LAST, id
    LIMIT 1
    """
)


class SqlAppointmentRepository:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def next_number(self, year: int) -> str:
        row = self._uow.connection.execute(_NEXT_NUMBER, {"year": year}).one()
        value = int(row.last_value)
        if value > 99999:
            raise YmsError(f"appointment number sequence exhausted for year {year}")
        return f"APT-{year % 100:02d}-{value:05d}"

    def add(self, appointment: Appointment, change: StatusChange) -> int:
        appointment_id = self._uow.connection.execute(
            _INSERT_APPOINTMENT,
            self._appointment_params(
                appointment,
                created_by=change.actor_ref,
                updated_by=change.actor_ref,
                for_insert=True,
            ),
        ).scalar_one()
        self._replace_references(int(appointment_id), appointment.references)
        self._insert_status_log(int(appointment_id), change)
        return int(appointment_id)

    def get(
        self, number: str, *, for_update: bool = False
    ) -> tuple[Appointment, tuple[StatusChange, ...]]:
        query = _SELECT_APPOINTMENT
        if for_update:
            query = text(str(_SELECT_APPOINTMENT) + " FOR UPDATE")
        row = self._uow.connection.execute(query, {"number": number}).first()
        if row is None:
            raise AppointmentNotFound(f"appointment {number} not found")
        refs = self._uow.connection.execute(
            _SELECT_REFERENCES, {"appointment_id": row.id}
        ).all()
        logs = self._uow.connection.execute(
            _SELECT_STATUS_LOG, {"appointment_id": row.id}
        ).all()
        appointment = self._to_appointment(row, refs)
        history = tuple(self._to_status_change(item) for item in logs)
        return appointment, history

    def save(
        self,
        appointment: Appointment,
        *,
        expected_version: int,
        change: StatusChange,
        schedule_change: ScheduleChange | None = None,
    ) -> None:
        appointment_id = self._uow.connection.execute(
            _UPDATE_APPOINTMENT,
            {
                **self._appointment_params(
                    appointment,
                    updated_by=change.actor_ref,
                ),
                "expected_version": expected_version,
            },
        ).scalar_one_or_none()
        if appointment_id is None:
            raise VersionConflict(
                f"appointment {appointment.number} version conflict "
                f"(expected {expected_version})"
            )
        appointment_id = int(appointment_id)
        self._replace_references(appointment_id, appointment.references)
        self._insert_status_log(appointment_id, change)
        if schedule_change is not None:
            self._uow.connection.execute(
                _INSERT_SCHEDULE,
                {
                    "appointment_id": appointment_id,
                    "previous_start": schedule_change.previous_start,
                    "previous_end": schedule_change.previous_end,
                    "new_start": schedule_change.new_start,
                    "new_end": schedule_change.new_end,
                    "previous_suggested_dock_id": schedule_change.previous_suggested_dock_id,
                    "reason_code": schedule_change.reason_code,
                    "comment": schedule_change.comment,
                    "occurred_at": schedule_change.occurred_at,
                    "actor_kind": schedule_change.actor_kind.value,
                    "actor_ref": schedule_change.actor_ref,
                },
            )

    def lock_dock(self, site_id: int, dock_id: int) -> Dock:
        row = self._uow.connection.execute(
            _LOCK_DOCK, {"site_id": site_id, "dock_id": dock_id}
        ).first()
        if row is None:
            raise DockNotAvailable(f"dock {dock_id} not found for site {site_id}")
        return Dock(
            id=int(row.id),
            site_id=int(row.site_id),
            code=str(row.code),
            name=str(row.name),
            direction=DockDirection(row.direction),
            is_active=bool(row.is_active),
            out_of_service_note=row.out_of_service_note,
            kind=DockKind(row.kind),
        )

    def booked_slots(self, dock_id: int, window: Slot) -> tuple[BookedSlot, ...]:
        return self.booked_slots_for_docks((dock_id,), window)

    def at_dock_number(self, dock_id: int) -> str | None:
        row = self._uow.connection.execute(
            _AT_DOCK_NUMBER, {"dock_id": dock_id}
        ).first()
        return None if row is None else str(row.number)

    def booked_slots_for_docks(
        self, dock_ids: tuple[int, ...], window: Slot
    ) -> tuple[BookedSlot, ...]:
        if not dock_ids:
            return ()
        rows = self._uow.connection.execute(
            _BOOKED_SLOTS_FOR_DOCKS,
            {
                "dock_ids": list(dock_ids),
                "window_start": window.start_utc,
                "window_end": window.end_utc,
            },
        ).all()
        result: list[BookedSlot] = []
        for row in rows:
            result.append(
                BookedSlot(
                    dock_id=int(row.effective_dock_id),
                    slot=Slot(
                        start_utc=row.start_at.astimezone(timezone.utc),
                        end_utc=row.end_at.astimezone(timezone.utc),
                    ),
                    status=AppointmentStatus(row.status),
                    appointment_number=str(row.number),
                )
            )
        return tuple(result)

    def _replace_references(
        self, appointment_id: int, references: tuple[AppointmentReference, ...]
    ) -> None:
        self._uow.connection.execute(
            _DELETE_REFERENCES, {"appointment_id": appointment_id}
        )
        for ref in references:
            self._uow.connection.execute(
                _INSERT_REFERENCE,
                {
                    "appointment_id": appointment_id,
                    "ref_type": ref.ref_type.value,
                    "ref_value": ref.ref_value,
                },
            )

    def _insert_status_log(self, appointment_id: int, change: StatusChange) -> None:
        self._uow.connection.execute(
            _INSERT_STATUS_LOG,
            {
                "appointment_id": appointment_id,
                "from_status": None if change.from_status is None else change.from_status.value,
                "to_status": change.to_status.value,
                "action": change.action.value,
                "reason_code": change.reason_code,
                "comment": change.comment,
                "occurred_at": change.occurred_at,
                "actor_kind": change.actor_kind.value,
                "actor_ref": change.actor_ref,
                "is_revert": change.is_revert,
            },
        )

    def _appointment_params(
        self,
        appointment: Appointment,
        *,
        updated_by: str | None,
        created_by: str | None = None,
        for_insert: bool = False,
    ) -> dict[str, object]:
        params: dict[str, object] = {
            "number": appointment.number,
            "site_id": appointment.site_id,
            "client_id": appointment.client_id,
            "direction": appointment.direction.value,
            "status": appointment.status.value,
            "start_at": appointment.slot.start_utc,
            "end_at": appointment.slot.end_utc,
            "suggested_dock_id": appointment.suggested_dock_id,
            "dock_id": appointment.dock_id,
            "notify_emails": list(appointment.notify_emails),
            "notes": appointment.notes,
            "carrier": appointment.carrier,
            "vehicle_type": appointment.vehicle_type,
            "container_or_trailer": appointment.container_or_trailer,
            "plate": appointment.plate,
            "driver_name": appointment.driver_name,
            "driver_phone": appointment.driver_phone,
            "expected_pallets": appointment.expected_pallets,
            "expected_cartons": appointment.expected_cartons,
            "receiving_type": appointment.receiving_type.value,
            "material_type": (
                None if appointment.material_type is None else appointment.material_type.value
            ),
            "source": appointment.source.value,
            "source_ref": appointment.source_ref,
            "arrived_late": appointment.arrived_late,
            "arrived_at": appointment.arrived_at,
            "docked_at": appointment.docked_at,
            "completed_at": appointment.completed_at,
            "captured_plate": appointment.captured_plate,
            "plate_confidence": appointment.plate_confidence,
            "reschedule_count": appointment.reschedule_count,
            "version": appointment.version,
            "last_event_at": appointment.last_event_at,
            "updated_by": updated_by,
        }
        if for_insert:
            params["created_by"] = created_by
        return params

    def _to_appointment(self, row: object, refs: list[object]) -> Appointment:
        references = tuple(
            AppointmentReference(ReferenceType(item.ref_type), str(item.ref_value))
            for item in refs
        )
        emails = tuple(row.notify_emails or ())
        return Appointment(
            number=str(row.number),
            site_id=int(row.site_id),
            client_id=int(row.client_id),
            direction=Direction(row.direction),
            status=AppointmentStatus(row.status),
            slot=Slot(
                start_utc=row.start_at.astimezone(timezone.utc),
                end_utc=row.end_at.astimezone(timezone.utc),
            ),
            suggested_dock_id=row.suggested_dock_id,
            dock_id=row.dock_id,
            references=references,
            notify_emails=emails,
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
            material_type=(
                None if row.material_type is None else MaterialType(row.material_type)
            ),
            source=AppointmentSource(row.source),
            source_ref=row.source_ref,
            arrived_late=bool(row.arrived_late),
            arrived_at=row.arrived_at,
            docked_at=row.docked_at,
            completed_at=row.completed_at,
            captured_plate=row.captured_plate,
            plate_confidence=float(row.plate_confidence) if row.plate_confidence is not None else None,
            reschedule_count=int(row.reschedule_count),
            version=int(row.version),
            last_event_at=row.last_event_at.astimezone(timezone.utc),
        )

    def _to_status_change(self, row: object) -> StatusChange:
        return StatusChange(
            from_status=None if row.from_status is None else AppointmentStatus(row.from_status),
            to_status=AppointmentStatus(row.to_status),
            action=AppointmentAction(row.action),
            reason_code=row.reason_code,
            comment=row.comment,
            occurred_at=row.occurred_at.astimezone(timezone.utc),
            actor_kind=ActorKind(row.actor_kind),
            actor_ref=row.actor_ref,
            is_revert=bool(row.is_revert),
        )
