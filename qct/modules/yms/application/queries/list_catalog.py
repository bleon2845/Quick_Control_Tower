"""Consultas simples de catálogo YMS."""

from __future__ import annotations

from dataclasses import dataclass

from qct.modules.yms.application.dto import ClientRow, DockRow, ReasonCodeRow, SiteRow
from qct.modules.yms.application.ports import CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.errors import SiteNotFound
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class ListSites:
    pass


class ListSitesHandler:
    def __init__(self, uow: UnitOfWork, catalog: CatalogReadModel) -> None:
        self._uow = uow
        self._catalog = catalog

    def __call__(self, query: ListSites) -> tuple[SiteRow, ...]:
        del query
        with self._uow:
            return self._catalog.sites(active_only=True)


@dataclass(frozen=True, slots=True)
class ListDocks:
    site_id: int
    scope: ClientScope


class ListDocksHandler:
    def __init__(self, uow: UnitOfWork, catalog: CatalogReadModel) -> None:
        self._uow = uow
        self._catalog = catalog

    def __call__(self, query: ListDocks) -> tuple[DockRow, ...]:
        require_company(query.scope, action="list docks")
        with self._uow:
            if not any(site.id == query.site_id for site in self._catalog.sites(active_only=False)):
                raise SiteNotFound(f"site {query.site_id} not found")
            return self._catalog.docks(query.site_id)


@dataclass(frozen=True, slots=True)
class ListClients:
    scope: ClientScope


class ListClientsHandler:
    def __init__(self, uow: UnitOfWork, catalog: CatalogReadModel) -> None:
        self._uow = uow
        self._catalog = catalog

    def __call__(self, query: ListClients) -> tuple[ClientRow, ...]:
        with self._uow:
            if query.scope.is_client:
                assert query.scope.client is not None
                return (query.scope.client,)
            return self._catalog.clients(active_only=True)


@dataclass(frozen=True, slots=True)
class ListReasonCodes:
    action: str


class ListReasonCodesHandler:
    def __init__(self, uow: UnitOfWork, catalog: CatalogReadModel) -> None:
        self._uow = uow
        self._catalog = catalog

    def __call__(self, query: ListReasonCodes) -> tuple[ReasonCodeRow, ...]:
        with self._uow:
            return self._catalog.reason_codes(query.action)
