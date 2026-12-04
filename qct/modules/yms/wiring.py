"""Une los puertos de YMS con sus implementaciones SQL."""

from __future__ import annotations

from qct.core.db.engine import get_engine
from qct.core.db.schema_guard import SchemaMissingError, require_relations
from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.commands.create_confirmed_appointment import (
    CreateConfirmedAppointmentHandler,
)
from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointmentHandler,
)
from qct.modules.yms.application.queries.get_appointment import GetAppointmentHandler
from qct.modules.yms.application.queries.get_available_slots import GetAvailableSlotsHandler
from qct.modules.yms.application.queries.get_dock_board import GetDockBoardHandler
from qct.modules.yms.application.queries.list_catalog import (
    ListClientsHandler,
    ListDocksHandler,
    ListReasonCodesHandler,
    ListSitesHandler,
)
from qct.modules.yms.infrastructure.read_models.appointment_read_model import (
    SqlAppointmentReadModel,
)
from qct.modules.yms.infrastructure.read_models.catalog_read_model import SqlCatalogReadModel
from qct.modules.yms.infrastructure.repositories.appointment_repository import (
    SqlAppointmentRepository,
)
from qct.modules.yms.application.scope import ClientScope, YmsActor, resolve_client_scope
from qct.modules.yms.infrastructure.schema_requirements import YMS


def _require_schema() -> None:
    require_relations(get_engine(), YMS)


def _uow() -> SqlUnitOfWork:
    _require_schema()
    return SqlUnitOfWork(get_engine())


def resolve_actor_scope(actor: YmsActor) -> ClientScope:
    """Abre una UoW breve para resolver el cliente YMS del actor."""
    uow = _uow()
    with uow:
        return resolve_client_scope(actor, SqlCatalogReadModel(uow))


def list_sites_handler() -> ListSitesHandler:
    uow = _uow()
    return ListSitesHandler(uow, SqlCatalogReadModel(uow))


def list_docks_handler() -> ListDocksHandler:
    uow = _uow()
    return ListDocksHandler(uow, SqlCatalogReadModel(uow))


def list_clients_handler() -> ListClientsHandler:
    uow = _uow()
    return ListClientsHandler(uow, SqlCatalogReadModel(uow))


def list_reason_codes_handler() -> ListReasonCodesHandler:
    uow = _uow()
    return ListReasonCodesHandler(uow, SqlCatalogReadModel(uow))


def get_dock_board_handler() -> GetDockBoardHandler:
    uow = _uow()
    return GetDockBoardHandler(uow, SqlCatalogReadModel(uow), SqlAppointmentReadModel(uow))


def get_available_slots_handler() -> GetAvailableSlotsHandler:
    uow = _uow()
    return GetAvailableSlotsHandler(
        uow, SqlCatalogReadModel(uow), SqlAppointmentRepository(uow)
    )


def get_appointment_handler() -> GetAppointmentHandler:
    uow = _uow()
    return GetAppointmentHandler(
        uow, SqlCatalogReadModel(uow), SqlAppointmentReadModel(uow)
    )


def request_appointment_handler() -> RequestAppointmentHandler:
    uow = _uow()
    return RequestAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def create_confirmed_appointment_handler() -> CreateConfirmedAppointmentHandler:
    uow = _uow()
    return CreateConfirmedAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


__all__ = [
    "SchemaMissingError",
    "list_sites_handler",
    "list_docks_handler",
    "list_clients_handler",
    "list_reason_codes_handler",
    "get_dock_board_handler",
    "get_available_slots_handler",
    "get_appointment_handler",
    "request_appointment_handler",
    "create_confirmed_appointment_handler",
]
