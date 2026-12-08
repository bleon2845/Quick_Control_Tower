"""Crea una solicitud (requested) con muelle sugerido automático."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.actions import feature_for_action
from qct.modules.yms.application.dto import CreateAppointmentResult, SiteRow
from qct.modules.yms.application.ports import AppointmentRepository, CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, force_client_id
from qct.modules.yms.application.slot_validation import build_validated_slot
from qct.modules.yms.application.suggest_dock import pick_suggested_dock
from qct.modules.yms.domain.appointment import (
    Appointment,
    AppointmentReference,
    AppointmentSource,
    ensure_direction_enabled,
)
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType, normalize_cargo
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.errors import SiteNotFound, YmsError
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.status import AppointmentAction
from qct.shared.ports import UnitOfWork

_ET = ZoneInfo("America/New_York")


@dataclass(frozen=True, slots=True)
class RequestAppointment:
    site_id: int
    client_id: int | None
    start_at: datetime
    duration_minutes: int
    references: tuple[AppointmentReference, ...]
    notify_emails: tuple[str, ...]
    notes: str | None
    carrier: str | None
    vehicle_type: str | None
    container_or_trailer: str | None
    plate: str | None
    driver_name: str | None
    driver_phone: str | None
    receiving_type: ReceivingType
    material_type: MaterialType | None
    quantity: int | None
    direction: Direction
    actor_user_id: int
    scope: ClientScope
    now: datetime


class RequestAppointmentHandler:
    def __init__(
        self,
        uow: UnitOfWork,
        repository: AppointmentRepository,
        catalog: CatalogReadModel,
    ) -> None:
        self._uow = uow
        self._repository = repository
        self._catalog = catalog

    def __call__(self, command: RequestAppointment) -> CreateAppointmentResult:
        feature_for_action(AppointmentAction.CREATE)
        now = command.now.astimezone(timezone.utc)
        ensure_direction_enabled(command.direction)
        with self._uow:
            site = require_active_site(self._catalog, command.site_id)
            client_id = force_client_id(command.scope, command.client_id)
            require_active_client(self._catalog, client_id)

            cargo = normalize_cargo(
                command.receiving_type,
                material_type=command.material_type,
                quantity=command.quantity,
            )
            slot = build_validated_slot(
                catalog=self._catalog,
                site=site,
                start_at=command.start_at,
                duration_minutes=command.duration_minutes,
                now=now,
            )
            suggested_dock_id = pick_suggested_dock(
                self._repository,
                self._catalog,
                site_id=site.id,
                slot=slot,
                direction=command.direction,
            )

            year = now.astimezone(_ET).year
            number = self._repository.next_number(year)
            appointment, change = Appointment.request(
                number=number,
                site_id=site.id,
                client_id=client_id,
                slot=slot,
                references=command.references,
                notify_emails=command.notify_emails,
                notes=command.notes,
                carrier=command.carrier,
                vehicle_type=command.vehicle_type,
                container_or_trailer=command.container_or_trailer,
                plate=command.plate,
                driver_name=command.driver_name,
                driver_phone=command.driver_phone,
                expected_pallets=cargo.expected_pallets,
                expected_cartons=cargo.expected_cartons,
                receiving_type=cargo.receiving_type,
                material_type=cargo.material_type,
                source=AppointmentSource.MANUAL,
                direction=command.direction,
                suggested_dock_id=suggested_dock_id,
                at=now,
                actor_kind=ActorKind.USER,
                actor_ref=str(command.actor_user_id),
            )
            self._repository.add(appointment, change)
            return CreateAppointmentResult(
                number=appointment.number,
                status=appointment.status,
                start_at=appointment.slot.start_utc,
                end_at=appointment.slot.end_utc,
                site_id=appointment.site_id,
                client_id=appointment.client_id,
                suggested_dock_id=appointment.suggested_dock_id,
                version=appointment.version,
                site_timezone=site.timezone,
            )


def require_active_site(catalog: CatalogReadModel, site_id: int) -> SiteRow:
    for site in catalog.sites(active_only=False):
        if site.id == site_id:
            if not site.is_active:
                raise YmsError(f"site {site_id} is inactive")
            return site
    raise SiteNotFound(f"site {site_id} not found")


def require_active_client(catalog: CatalogReadModel, client_id: int) -> None:
    for client in catalog.clients(active_only=False):
        if client.id == client_id:
            if not client.is_active:
                raise YmsError(f"client {client_id} is inactive")
            return
    raise YmsError(f"client {client_id} not found")
