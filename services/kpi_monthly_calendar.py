"""Shared calendar rules for KPI monthly archive/recent layers (Inbound + Outbound)."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone

_DEFAULT_BOUNDARY_DAY = 5


def monthly_boundary_day() -> int:
    """Days 1–N of month keep previous + current month in ``*_recent``."""
    raw = (
        os.environ.get("ETL_KPI_MONTHLY_BOUNDARY_DAY")
        or os.environ.get("ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY")
        or os.environ.get("ETL_INBOUND_MONTHLY_BOUNDARY_DAY")
        or str(_DEFAULT_BOUNDARY_DAY)
    ).strip()
    try:
        return max(1, min(28, int(raw)))
    except ValueError:
        return _DEFAULT_BOUNDARY_DAY


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _previous_month(month_start: date) -> date:
    return _month_start(month_start - timedelta(days=1))


def months_to_refresh_recent(*, run_at: datetime | None = None) -> list[date]:
    now = run_at or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    current = _month_start(today)
    if today.day <= monthly_boundary_day():
        return sorted([_previous_month(current), current])
    return [current]


def archive_cutoff_exclusive(*, run_at: datetime | None = None) -> date:
    return min(months_to_refresh_recent(run_at=run_at))


def months_to_freeze(*, run_at: datetime | None = None) -> list[date]:
    now = run_at or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    if today.day <= monthly_boundary_day():
        return []
    return [_previous_month(_month_start(today))]
