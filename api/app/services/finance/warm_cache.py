"""Warm Finance Redis/memory caches after dashboard snapshots."""

from __future__ import annotations

import logging

from api.app.services.finance.charts_service import build_finance_charts
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.response_cache import invalidate_finance_response_cache
from api.app.services.finance.summary_service import build_finance_summary
from api.app.services.finance.tables_service import build_finance_tables_meta
from services.finance_budget import load_budget_periods
from services.finance_quickbooks_sync_window import (
    PREVIOUS_MONTH_OVERLAP_DAY,
    previous_calendar_month,
)
from services.finance_view_context import colombia_today, load_last_analysis_period

logger = logging.getLogger("qct.finance.warm")


def _calendar_default_period() -> tuple[int, int]:
    today = colombia_today()
    if today.day <= PREVIOUS_MONTH_OVERLAP_DAY:
        return previous_calendar_month(today)
    return today.year, today.month


def default_finance_warm_periods() -> list[tuple[int, int]]:
    """Default + mes calendario actual + meses con presupuesto desde el mes actual."""
    today = colombia_today()
    current = (today.year, today.month)
    periods: list[tuple[int, int]] = [_calendar_default_period()]
    if current not in periods:
        periods.append(current)
    try:
        for year, month in load_budget_periods():
            period = (int(year), int(month))
            if period >= current and period not in periods:
                periods.append(period)
    except Exception:
        logger.exception("Failed loading budget periods for finance cache warm")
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
