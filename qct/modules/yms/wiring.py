"""Une los puertos de YMS con sus implementaciones SQL."""

from __future__ import annotations

from qct.core.db.engine import get_engine
from qct.core.db.schema_guard import SchemaMissingError, require_relations
from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.application.commands.add_closure import AddClosureHandler
from qct.modules.yms.application.commands.approve_appointment import (
    ApproveAppointmentHandler,
)
from qct.modules.yms.application.commands.cancel_appointment import (
    CancelAppointmentHandler,
)
from qct.modules.yms.application.commands.check_in_appointment import (
    CheckInAppointmentHandler,
)
from qct.modules.yms.application.commands.complete_appointment import (
    CompleteAppointmentHandler,
)
from qct.modules.yms.application.commands.create_dock_settings import CreateDockHandler
from qct.modules.yms.application.commands.dock_in_appointment import (
    DockInAppointmentHandler,
)
from qct.modules.yms.application.commands.import_us_holidays import ImportUsHolidaysHandler
from qct.modules.yms.application.commands.mark_no_show_appointment import (
    MarkNoShowAppointmentHandler,
)
from qct.modules.yms.application.commands.modify_appointment import (
    ModifyAppointmentHandler,
)
from qct.modules.yms.application.commands.reject_appointment import (
    RejectAppointmentHandler,
)
from qct.modules.yms.application.commands.remove_closure import RemoveClosureHandler
from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointmentHandler,
)
from qct.modules.yms.application.commands.reschedule_appointment import (
    RescheduleAppointmentHandler,
)
from qct.modules.yms.application.commands.revert_appointment import (
    RevertAppointmentHandler,
)
from qct.modules.yms.application.commands.update_dock_settings import UpdateDockHandler
from qct.modules.yms.application.commands.update_driver import UpdateDriverHandler
from qct.modules.yms.application.commands.update_site_tolerances import (
    UpdateSiteTolerancesHandler,
)
from qct.modules.yms.application.commands.update_weekly_hours import (
    UpdateWeeklyHoursHandler,
)
from qct.modules.yms.application.queries.get_appointment import GetAppointmentHandler
from qct.modules.yms.application.queries.get_available_ends import GetAvailableEndsHandler
from qct.modules.yms.application.queries.get_available_slots import GetAvailableSlotsHandler
from qct.modules.yms.application.queries.get_dock_board import GetDockBoardHandler
from qct.modules.yms.application.queries.get_dock_options import GetDockOptionsHandler
from qct.modules.yms.application.queries.get_site_settings import GetSiteSettingsHandler
from qct.modules.yms.application.queries.list_catalog import (
    ListClientsHandler,
    ListDocksHandler,
    ListReasonCodesHandler,
    ListSitesHandler,
)
from qct.modules.yms.application.queries.preview_us_holidays import PreviewUsHolidaysHandler
from qct.modules.yms.application.scope import ClientScope, YmsActor, resolve_client_scope
from qct.modules.yms.infrastructure.read_models.appointment_read_model import (
    SqlAppointmentReadModel,
)
from qct.modules.yms.infrastructure.read_models.catalog_read_model import SqlCatalogReadModel
from qct.modules.yms.infrastructure.repositories.appointment_repository import (
    SqlAppointmentRepository,
)
from qct.modules.yms.infrastructure.repositories.site_settings_repository import (
    SqlSiteSettingsRepository,
)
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


def get_available_ends_handler() -> GetAvailableEndsHandler:
    uow = _uow()
    return GetAvailableEndsHandler(
        uow, SqlCatalogReadModel(uow), SqlAppointmentRepository(uow)
    )


def update_driver_handler() -> UpdateDriverHandler:
    uow = _uow()
    return UpdateDriverHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def approve_appointment_handler() -> ApproveAppointmentHandler:
    uow = _uow()
    return ApproveAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def reject_appointment_handler() -> RejectAppointmentHandler:
    uow = _uow()
    return RejectAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def cancel_appointment_handler() -> CancelAppointmentHandler:
    uow = _uow()
    return CancelAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def reschedule_appointment_handler() -> RescheduleAppointmentHandler:
    uow = _uow()
    return RescheduleAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def modify_appointment_handler() -> ModifyAppointmentHandler:
    uow = _uow()
    return ModifyAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def get_dock_options_handler() -> GetDockOptionsHandler:
    uow = _uow()
    return GetDockOptionsHandler(
        uow, SqlCatalogReadModel(uow), SqlAppointmentRepository(uow)
    )


def check_in_appointment_handler() -> CheckInAppointmentHandler:
    uow = _uow()
    return CheckInAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def dock_in_appointment_handler() -> DockInAppointmentHandler:
    uow = _uow()
    return DockInAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def complete_appointment_handler() -> CompleteAppointmentHandler:
    uow = _uow()
    return CompleteAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def mark_no_show_appointment_handler() -> MarkNoShowAppointmentHandler:
    uow = _uow()
    return MarkNoShowAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
    )


def revert_appointment_handler() -> RevertAppointmentHandler:
    uow = _uow()
    return RevertAppointmentHandler(
        uow, SqlAppointmentRepository(uow), SqlCatalogReadModel(uow)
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


def get_site_settings_handler() -> GetSiteSettingsHandler:
    uow = _uow()
    return GetSiteSettingsHandler(uow, SqlCatalogReadModel(uow))


def preview_us_holidays_handler() -> PreviewUsHolidaysHandler:
    uow = _uow()
    return PreviewUsHolidaysHandler(uow, SqlCatalogReadModel(uow))


def update_weekly_hours_handler() -> UpdateWeeklyHoursHandler:
    uow = _uow()
    return UpdateWeeklyHoursHandler(
        uow, SqlCatalogReadModel(uow), SqlSiteSettingsRepository(uow)
    )


def update_site_tolerances_handler() -> UpdateSiteTolerancesHandler:
    uow = _uow()
    return UpdateSiteTolerancesHandler(uow, SqlSiteSettingsRepository(uow))


def add_closure_handler() -> AddClosureHandler:
    uow = _uow()
    return AddClosureHandler(uow, SqlSiteSettingsRepository(uow))


def remove_closure_handler() -> RemoveClosureHandler:
    uow = _uow()
    return RemoveClosureHandler(uow, SqlSiteSettingsRepository(uow))


def import_us_holidays_handler() -> ImportUsHolidaysHandler:
    uow = _uow()
    return ImportUsHolidaysHandler(uow, SqlSiteSettingsRepository(uow))


def create_dock_settings_handler() -> CreateDockHandler:
    uow = _uow()
    return CreateDockHandler(uow, SqlSiteSettingsRepository(uow))


def update_dock_settings_handler() -> UpdateDockHandler:
    uow = _uow()
    return UpdateDockHandler(
        uow, SqlCatalogReadModel(uow), SqlSiteSettingsRepository(uow)
    )


__all__ = [
    "SchemaMissingError",
    "list_sites_handler",
    "list_docks_handler",
    "list_clients_handler",
    "list_reason_codes_handler",
    "get_dock_board_handler",
    "get_available_slots_handler",
    "get_available_ends_handler",
    "update_driver_handler",
    "approve_appointment_handler",
    "reject_appointment_handler",
    "cancel_appointment_handler",
    "reschedule_appointment_handler",
    "modify_appointment_handler",
    "check_in_appointment_handler",
    "dock_in_appointment_handler",
    "complete_appointment_handler",
    "mark_no_show_appointment_handler",
    "revert_appointment_handler",
    "get_dock_options_handler",
    "get_appointment_handler",
    "request_appointment_handler",
    "get_site_settings_handler",
    "preview_us_holidays_handler",
    "update_weekly_hours_handler",
    "update_site_tolerances_handler",
    "add_closure_handler",
    "remove_closure_handler",
    "import_us_holidays_handler",
    "create_dock_settings_handler",
    "update_dock_settings_handler",
]
