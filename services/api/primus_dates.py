"""Helpers de fechas Primus (sin credenciales)."""

from __future__ import annotations

import calendar
import os
from datetime import date, timedelta
from typing import Iterator


def last_n_days_range(
    *,
    days: int | None = None,
    today: date | None = None,
) -> tuple[str, str]:
    """Ultimos N dias inclusive hasta hoy (YYYY-MM-DD)."""
    if days is None:
        days = int(os.environ.get("PRIMUS_SYNC_LOOKBACK_DAYS") or "3")
    if days < 1:
        raise ValueError("lookback days must be >= 1")
    d = today or date.today()
    date_from = (d - timedelta(days=days - 1)).isoformat()
    date_to = d.isoformat()
    return date_from, date_to


def ytd_date_range(
    *,
    year: int | None = None,
    today: date | None = None,
) -> tuple[date, date]:
    """``[1-ene-year, today]`` para backfill histórico del año."""
    d = today or date.today()
    if year is None:
        raw = (os.environ.get("PRIMUS_BACKFILL_YEAR") or "").strip()
        year = int(raw) if raw else d.year
    start = date(int(year), 1, 1)
    if start > d:
        raise ValueError(f"YTD start {start} is after today {d}")
    return start, d


def iter_month_chunks(date_from: date, date_to: date) -> Iterator[tuple[date, date]]:
    """Parte un rango en chunks mensuales inclusive (seguro para APIs Primus)."""
    if date_from > date_to:
        raise ValueError(f"date_from {date_from} > date_to {date_to}")
    cursor = date_from
    while cursor <= date_to:
        last_day = calendar.monthrange(cursor.year, cursor.month)[1]
        month_end = date(cursor.year, cursor.month, last_day)
        chunk_end = min(month_end, date_to)
        yield cursor, chunk_end
        cursor = chunk_end + timedelta(days=1)
