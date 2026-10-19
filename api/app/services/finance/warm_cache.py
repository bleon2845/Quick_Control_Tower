"""Warm Finance Redis/memory caches after dashboard snapshots."""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from api.app.services.finance.charts_service import build_finance_charts
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.response_cache import invalidate_finance_response_cache
from api.app.services.finance.summary_service import build_finance_summary
from api.app.services.finance.tables_service import build_finance_tables_meta
from services.finance_quickbooks_sync_window import (
    PREVIOUS_MONTH_OVERLAP_DAY,
    previous_calendar_month,
)
from services.finance_view_context import load_last_analysis_period

logger = logging.getLogger("qct.finance.warm")

_CO_TZ = ZoneInfo("America/Bogota")


def _calendar_default_period() -> tuple[int, int]:
    today = datetime.now(_CO_TZ).date()
    if today.day <= PREVIOUS_MONTH_OVERLAP_DAY:
        return previous_calendar_month(today)
    return today.year, today.month


def default_finance_warm_periods() -> list[tuple[int, int]]:
    periods: list[tuple[int, int]] = [_calendar_default_period()]
    last = load_last_analysis_period()
    if last and last not in periods:
        periods.append(last)
    return periods


def warm_finance_caches(*, periods: list[tuple[int, int]] | None = None) -> None:
    """Invalidate then preload summary/charts/tables_meta for default months."""
    try:
        invalidate_finance_response_cache()
    except Exception:
        logger.exception("Failed to invalidate finance cache before warm")

    targets = periods or default_finance_warm_periods()
    for year, month in targets:
        params = FinanceFilterParams(
            year=year,
            month=month,
            business_line="All",
            bdm="All",
            customer="All",
        )
        try:
            build_finance_summary(params)
            build_finance_charts(params)
            build_finance_tables_meta(params)
            logger.info("Warmed finance caches for %s-%02d", year, month)
        except Exception:
            logger.exception("Failed to warm finance caches for %s-%02d", year, month)
