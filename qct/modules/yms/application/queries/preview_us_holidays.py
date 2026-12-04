"""Vista previa de festivos federales USA para un año."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import UsHolidayPreviewRow
from qct.modules.yms.application.ports import CatalogReadModel
from qct.modules.yms.application.scope import ClientScope, require_company
from qct.modules.yms.domain.errors import InvalidConfig, SiteNotFound
from qct.modules.yms.domain.site_time import to_local
from qct.modules.yms.domain.us_holidays import us_federal_holidays
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class PreviewUsHolidays:
    site_id: int
    year: int
    scope: ClientScope
    now: datetime


class PreviewUsHolidaysHandler:
    def __init__(self, uow: UnitOfWork, catalog: CatalogReadModel) -> None:
        self._uow = uow
        self._catalog = catalog

    def __call__(self, query: PreviewUsHolidays) -> tuple[UsHolidayPreviewRow, ...]:
        require_company(query.scope, action="preview US holidays")
        if query.year < 2000 or query.year > 2100:
            raise InvalidConfig("year out of range")
        with self._uow:
            site = next(
                (row for row in self._catalog.sites(active_only=False) if row.id == query.site_id),
                None,
            )
            if site is None:
                raise SiteNotFound(f"site {query.site_id} not found")
            holidays = us_federal_holidays(query.year)
            # Observed dates can fall outside the civil year (e.g. New Year's Sat → Fri Dec 31).
            observed_days = [item.observed_on for item in holidays]
            from_day = min(observed_days + [date(query.year, 1, 1)])
            to_day = max(observed_days + [date(query.year, 12, 31)])
            existing = {
                row.closed_on
                for row in self._catalog.closures(site.id, from_day, to_day)
            }
            today = to_local(query.now, ZoneInfo(site.timezone)).date()
            return tuple(
                UsHolidayPreviewRow(
                    observed_on=item.observed_on,
                    name=item.name,
                    already_exists=item.observed_on in existing,
                    is_past=item.observed_on < today,
                )
                for item in holidays
            )
