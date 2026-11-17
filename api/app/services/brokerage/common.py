"""Shared filter params for Brokerage dashboard."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from typing import Literal

ModeCode = Literal["ALL", "LTL", "FTL", "DEDICATED", "TRANSFER", "DRAYAGE"]


@dataclass(frozen=True)
class BrokerageFilterParams:
    mode: ModeCode = "ALL"
    comercial: str = "ALL"
    client: str = "ALL"
    bdm: str = "ALL"
    assigned_bdm: str = "ALL"
    transit_status: str = "ALL"
    year: int = 0
    month: int = 0


def resolve_period(year: int, month: int) -> tuple[int, int]:
    """Default empty/invalid period to the current calendar month."""
    today = date.today()
    y = year if year and year > 0 else today.year
    m = month if month and 1 <= month <= 12 else today.month
    return y, m


def month_booked_bounds(year: int, month: int) -> tuple[str, str]:
    """Inclusive booked-date ISO range for a calendar month."""
    y, m = resolve_period(year, month)
    last = calendar.monthrange(y, m)[1]
    return f"{y:04d}-{m:02d}-01", f"{y:04d}-{m:02d}-{last:02d}"


def year_booked_bounds(year: int) -> tuple[str, str]:
    """Inclusive booked-date ISO range for a calendar year (monthly chart)."""
    y, _ = resolve_period(year, 1)
    return f"{y:04d}-01-01", f"{y:04d}-12-31"
