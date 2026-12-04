"""Carga toda la configuración de un sitio para la pantalla de settings."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import SiteSettingsResult
from qct.modules.yms.application.ports import CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.errors import SiteNotFound
from qct.modules.yms.domain.site_time import to_local
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetSiteSettings:
    site_id: int
    scope: ClientScope
    now: datetime


class GetSiteSettingsHandler:
    def __init__(self, uow: UnitOfWork, catalog: CatalogReadModel) -> None:
        self._uow = uow
        self._catalog = catalog

    def __call__(self, query: GetSiteSettings) -> SiteSettingsResult:
        require_company(query.scope, action="view site settings")
        with self._uow:
            site = None
            for row in self._catalog.sites(active_only=False):
                if row.id == query.site_id:
                    site = row
                    break
            if site is None:
                raise SiteNotFound(f"site {query.site_id} not found")

            tz = ZoneInfo(site.timezone)
            today = to_local(query.now, tz).date()
            far = today + timedelta(days=365 * 5)
            return SiteSettingsResult(
                site=site,
                windows=self._catalog.operating_windows(site.id),
                closures=self._catalog.closures(site.id, today, far),
                docks=self._catalog.docks(site.id),
                last_changes=self._catalog.last_config_changes(site.id),
            )
