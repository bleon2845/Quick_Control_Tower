"""Días hábiles US (lun–vie, excl. festivos) para Budget Compliance."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from services.finance_holidays import load_holiday_date_set


@dataclass(frozen=True)
class MonthBusinessMetrics:
    work_days: int
    cutoff_days: int
    pct_execution: float

    @property
    def remaining_work_days(self) -> int:
        return max(int(self.work_days) - int(self.cutoff_days), 0)


def _holiday_set() -> set[pd.Timestamp]:
    return load_holiday_date_set()


def is_us_business_day(day: date | pd.Timestamp, *, holidays: set[pd.Timestamp] | None = None) -> bool:
    """Lunes a viernes, excluyendo festivos en ``finance_holidays``."""
    ts = pd.Timestamp(day).normalize()
    holiday_dates = holidays if holidays is not None else _holiday_set()
    return ts.weekday() < 5 and ts not in holiday_dates


def business_days_in_month(year: int, month: int, *, holidays: set[pd.Timestamp] | None = None) -> list[pd.Timestamp]:
    """Lista de días hábiles del mes (orden cronológico)."""
    holiday_dates = holidays if holidays is not None else _holiday_set()
    start = pd.Timestamp(year=year, month=month, day=1)
    end = start + pd.offsets.MonthEnd(0)
    days: list[pd.Timestamp] = []
    current = start
    while current <= end:
        if is_us_business_day(current, holidays=holiday_dates):
            days.append(current.normalize())
        current += pd.Timedelta(days=1)
    return days


def compute_month_business_metrics(
    year: int,
    month: int,
    *,
    as_of: date | pd.Timestamp | None = None,
) -> MonthBusinessMetrics:
    """
    - **Work Days:** días hábiles totales del mes analizado.
    - **Cutoff Days:** hábiles desde el primer hábil del mes hasta ayer (mes actual),
      o el mes completo si el período ya terminó.
    - **% Execution:** Cutoff Days / Work Days.
    """
    holidays = _holiday_set()
    month_days = business_days_in_month(year, month, holidays=holidays)
    work_days = len(month_days)
    if work_days == 0:
        return MonthBusinessMetrics(work_days=0, cutoff_days=0, pct_execution=0.0)

    today = pd.Timestamp(as_of or pd.Timestamp.today()).normalize()
    month_start = pd.Timestamp(year=year, month=month, day=1)
    month_end = month_start + pd.offsets.MonthEnd(0)

    if (today.year, today.month) < (year, month):
        cutoff_days = 0
    elif (today.year, today.month) > (year, month):
        cutoff_days = work_days
    else:
        yesterday = today - pd.Timedelta(days=1)
        if yesterday < month_start:
            cutoff_days = 0
        else:
            cutoff_days = sum(
                1 for d in month_days if month_start <= d <= min(yesterday, month_end)
            )

    pct = cutoff_days / work_days if work_days else 0.0
    return MonthBusinessMetrics(
        work_days=work_days,
        cutoff_days=cutoff_days,
        pct_execution=pct,
    )


def month_business_metrics_table(metrics: MonthBusinessMetrics) -> pd.DataFrame:
    """Tabla horizontal: Work Days, Cutoff Days, Remaining Working Days, % Execution."""
    from utils.formatters import format_number

    pct_label = f"{format_number(metrics.pct_execution * 100, decimals=2)}%"
    return pd.DataFrame(
        [
            {
                "Work Days": metrics.work_days,
                "Cutoff Days": metrics.cutoff_days,
                "Remaining Working Days": metrics.remaining_work_days,
                "% Execution": pct_label,
            }
        ]
    )
