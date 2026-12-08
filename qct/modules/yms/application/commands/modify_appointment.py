"""Modifica datos de una cita (solo personal; requested/confirmed)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from qct.modules.yms.application.actions import feature_allows_write
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, YmsForbidden, require_company
from qct.modules.yms.domain.appointment import UNSET, AppointmentReference
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType
from qct.modules.yms.domain.errors import AppointmentNotFound, VersionConflict, YmsError
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.vehicle_types import is_vehicle_type_code
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class ModifyAppointment:
    number: str
    expected_version: int
    actor_user_id: int
    scope: ClientScope
    features: dict
    now: datetime
    # Campos opcionales: ausente = UNSET; presente None = borrar.
    fields_set: frozenset[str]
    references: tuple[AppointmentReference, ...] | None = None
    notify_emails: tuple[str, ...] | None = None
    notes: str | None = None
    carrier: str | None = None
    vehicle_type: str | None = None
    container_or_trailer: str | None = None
    plate: str | None = None
    driver_name: str | None = None
    driver_phone: str | None = None
    quantity: int | None = None


_MUTABLE = frozenset(
    {
        "references",
        "notify_emails",
        "notes",
        "carrier",
        "vehicle_type",
        "container_or_trailer",
        "plate",
        "driver_name",
        "driver_phone",
        "quantity",
    }
)


class ModifyAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: ModifyAppointment) -> None:
        now = command.now.astimezone(timezone.utc)
        present = frozenset(command.fields_set) & _MUTABLE
        if not present:
            raise YmsError("at least one field is required")

        with self._uow:
            appointment, _history = self._repository.get(
                command.number, for_update=True
            )
            if command.scope.is_client:
                if command.scope.client_id != appointment.client_id:
                    raise AppointmentNotFound(
                        f"appointment {command.number} not found"
                    )
                raise YmsForbidden("clients cannot modify appointments")
            require_company(command.scope, action="modify appointments")
            if not feature_allows_write(command.features, "modify"):
                raise YmsForbidden("modify write required")
            if command.expected_version != appointment.version:
                raise VersionConflict(
                    f"appointment {appointment.number} version conflict "
                    f"(expected {command.expected_version})"
                )

            kwargs: dict[str, Any] = {
                "at": now,
                "actor_kind": ActorKind.USER,
                "actor_ref": str(command.actor_user_id),
                "comment": None,
            }
            if "references" in present:
                kwargs["references"] = command.references or ()
            if "notify_emails" in present:
                kwargs["notify_emails"] = command.notify_emails or ()
            if "notes" in present:
                kwargs["notes"] = command.notes
            if "carrier" in present:
                kwargs["carrier"] = command.carrier
            if "vehicle_type" in present:
                if command.vehicle_type is not None and not is_vehicle_type_code(
                    command.vehicle_type
                ):
                    raise YmsError(f"invalid vehicle_type {command.vehicle_type!r}")
                kwargs["vehicle_type"] = command.vehicle_type
            if "container_or_trailer" in present:
                kwargs["container_or_trailer"] = command.container_or_trailer
            if "plate" in present:
                kwargs["plate"] = command.plate
            if "driver_name" in present:
                kwargs["driver_name"] = command.driver_name
            if "driver_phone" in present:
                kwargs["driver_phone"] = command.driver_phone
            if "quantity" in present:
                if appointment.receiving_type is ReceivingType.RETURN:
                    raise YmsError("quantity does not apply to return receiving")
                if appointment.material_type is MaterialType.CARTONS:
                    kwargs["expected_cartons"] = command.quantity
                    kwargs["expected_pallets"] = None
                elif appointment.material_type is MaterialType.PALLETS:
                    kwargs["expected_pallets"] = command.quantity
                    kwargs["expected_cartons"] = None
                else:
                    raise YmsError("material_type required to set quantity")

            # Campos no enviados quedan UNSET (valor por defecto de modify).
            for key in (
                "references",
                "notify_emails",
                "notes",
                "carrier",
                "vehicle_type",
                "container_or_trailer",
                "plate",
                "driver_name",
                "driver_phone",
                "expected_pallets",
                "expected_cartons",
            ):
                kwargs.setdefault(key, UNSET)

            updated, change = appointment.modify(**kwargs)
            self._repository.save(
                updated,
                expected_version=command.expected_version,
                change=change,
            )
