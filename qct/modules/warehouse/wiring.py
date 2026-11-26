"""Une los puertos de ASN abierto con sus implementaciones."""

from __future__ import annotations

import os

from qct.core.db.engine import get_engine
from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.warehouse.application.commands.load_open_asn import LoadOpenAsnHandler
from qct.modules.warehouse.application.queries.get_receiving_board import GetReceivingBoardHandler
from qct.modules.warehouse.application.queries.get_receiving_dashboard import GetReceivingDashboardHandler
from qct.modules.warehouse.application.queries.list_open_asn import ListOpenAsnHandler
from qct.modules.warehouse.infrastructure.gateways.mintsoft_asn_open import MintsoftAsnOpenGateway
from qct.modules.warehouse.infrastructure.read_models.open_asn_read_model import SqlOpenAsnReadModel
from qct.modules.warehouse.infrastructure.repositories.open_asn_repository import SqlOpenAsnRepository


def open_asn_gateway() -> MintsoftAsnOpenGateway:
    page_size = _positive("ETL_ASN_OPEN_PAGE_SIZE", 100)
    max_pages = _positive("ETL_ASN_OPEN_MAX_PAGES", 20)
    return MintsoftAsnOpenGateway(page_size=page_size, max_pages=max_pages)


def load_open_asn_handler() -> LoadOpenAsnHandler:
    uow = SqlUnitOfWork(get_engine())
    return LoadOpenAsnHandler(uow, SqlOpenAsnRepository(uow))


def get_receiving_dashboard_handler() -> GetReceivingDashboardHandler:
    uow = SqlUnitOfWork(get_engine())
    return GetReceivingDashboardHandler(uow, SqlOpenAsnReadModel(uow))


def get_receiving_board_handler() -> GetReceivingBoardHandler:
    uow = SqlUnitOfWork(get_engine())
    return GetReceivingBoardHandler(uow, SqlOpenAsnReadModel(uow))


def list_open_asn_handler() -> ListOpenAsnHandler:
    uow = SqlUnitOfWork(get_engine())
    return ListOpenAsnHandler(uow, SqlOpenAsnReadModel(uow))


def _positive(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default
