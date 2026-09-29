"""Ventana de sync QBO: mes actual hasta hoy; mes anterior hasta el día 10."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta

PREVIOUS_MONTH_OVERLAP_DAY = 10


def previous_calendar_month(day: date) -> tuple[int, int]:
    first = date(day.year, day.month, 1)
    prev = first - timedelta(days=1)
    return prev.year, prev.month


def month_bounds(year: int, month: int) -> tuple[date, date]:
    last = monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def quickbooks_qbo_sync_windows(today: date | None = None) -> tuple[tuple[date, date], ...]:
    """
    Mes en curso: día 1 hasta ``today`` (no futuro).
    Hasta el día 10 inclusive también incluye el mes calendario anterior completo.
    """
    day = today or date.today()
    current_start, current_month_end = month_bounds(day.year, day.month)
    current_end = min(day, current_month_end)
    windows: list[tuple[date, date]] = [(current_start, current_end)]
    if day.day <= PREVIOUS_MONTH_OVERLAP_DAY:
        prev_year, prev_month = previous_calendar_month(day)
        windows.append(month_bounds(prev_year, prev_month))
    return tuple(sorted(windows))
