"""Period-over-period deltas for outbound KPI summary cards."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from services import filters
from services.constants.outbound_constants import HISTORICAL_DATE_COLUMN

MONTH_NAME_TO_NUM: dict[str, int] = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}
NUM_TO_MONTH_NAME = {value: key for key, value in MONTH_NAME_TO_NUM.items()}

PRIOR_QUARTER: dict[str, str] = {"Q1": "Q4", "Q2": "Q1", "Q3": "Q2", "Q4": "Q3"}

SUMMARY_DELTA_METRICS: tuple[str, ...] = (
    "total_orders",
    "on_time_pct",
    "on_time_net_pct",
    "late_pct",
    "late_net_pct",
    "cutoff_on_time_pct",
    "cutoff_late_pct",
    "in_full_pct",
    "in_full_net_pct",
    "total_lines",
    "avg_lines_per_order",
    "total_quantity",
    "avg_quantity_per_order",
)

INVERSE_DELTA_METRICS = frozenset({"late_pct", "late_net_pct", "cutoff_late_pct"})
FLAT_THRESHOLD_PCT = 1.0

METRIC_VALUE_KIND: dict[str, str] = {
    "total_orders": "count",
    "on_time_pct": "percent",
    "on_time_net_pct": "percent",
    "late_pct": "percent",
    "late_net_pct": "percent",
    "cutoff_on_time_pct": "percent",
    "cutoff_late_pct": "percent",
    "in_full_pct": "percent",
    "in_full_net_pct": "percent",
    "total_lines": "count",
    "avg_lines_per_order": "decimal",
    "total_quantity": "count",
    "avg_quantity_per_order": "decimal",
}

METRIC_UNITS: dict[str, str] = {
    "total_orders": "orders",
    "total_lines": "lines",
    "total_quantity": "units",
}

DATE_COLUMN = HISTORICAL_DATE_COLUMN
CLIENT_COLUMN = "CLIENTSHORTNAME"


@dataclass(frozen=True)
class ComparisonContext:
    comparison_label: str
    df_prior: pd.DataFrame
    df_current_delta: pd.DataFrame | None = None


def _empty_delta(comparison_label: str = "") -> dict[str, Any]:
    return {
        "pctChange": None,
        "direction": "flat",
        "sentiment": "neutral",
        "comparisonLabel": comparison_label,
        "priorValue": None,
        "valueKind": "count",
        "unit": None,
    }


def compute_pct_change(current: float, prior: float) -> float | None:
    if prior == 0:
        if current == 0:
            return None
        return 100.0
    return round(((current - prior) / prior) * 100, 1)


def _delta_direction(pct_change: float | None) -> str:
    if pct_change is None or abs(pct_change) < FLAT_THRESHOLD_PCT:
        return "flat"
    return "up" if pct_change > 0 else "down"


def _delta_sentiment(pct_change: float | None, metric_key: str) -> str:
    if pct_change is None or abs(pct_change) < FLAT_THRESHOLD_PCT:
        return "neutral"
    improving = pct_change > 0
    if metric_key in INVERSE_DELTA_METRICS:
        improving = not improving
    return "positive" if improving else "negative"


def build_summary_deltas(
    summary_current: dict[str, Any],
    summary_prior: dict[str, Any],
    comparison_label: str,
) -> dict[str, dict[str, Any]]:
    deltas: dict[str, dict[str, Any]] = {}
    for key in SUMMARY_DELTA_METRICS:
        current_val = float(summary_current.get(key, 0) or 0)
        prior_val = float(summary_prior.get(key, 0) or 0)
        pct_change = compute_pct_change(current_val, prior_val)
        deltas[key] = {
            "pctChange": pct_change,
            "direction": _delta_direction(pct_change),
            "sentiment": _delta_sentiment(pct_change, key),
            "comparisonLabel": comparison_label,
            "priorValue": prior_val,
            "valueKind": METRIC_VALUE_KIND.get(key, "count"),
            "unit": METRIC_UNITS.get(key),
        }
    return deltas


def _apply_outbound_filters(
    df: pd.DataFrame,
    *,
    year: str,
    month: str,
    period: str,
    client: str,
) -> pd.DataFrame:
    return filters.apply_analysis_filters(
        df,
        month_filter=month,
        client_filter=client,
        period_filter=period,
        date_column=DATE_COLUMN,
        client_column=CLIENT_COLUMN,
        year_filter=year,
    )


def _filter_year_month(df: pd.DataFrame, year: int, month: int) -> pd.DataFrame:
    if df.empty or DATE_COLUMN not in df.columns:
        return df.iloc[0:0].copy()
    dates = pd.to_datetime(df[DATE_COLUMN], errors="coerce")
    mask = dates.dt.year.eq(year) & dates.dt.month.eq(month)
    return df[mask & dates.notna()].copy()


def _latest_year_month(df: pd.DataFrame) -> tuple[int, int] | None:
    if df.empty or DATE_COLUMN not in df.columns:
        return None
    dates = pd.to_datetime(df[DATE_COLUMN], errors="coerce").dropna()
    if dates.empty:
        return None
    max_date = dates.max()
    return int(max_date.year), int(max_date.month)


def _prior_calendar_month(year: int, month: int) -> tuple[int, int]:
    if month == 1:
        return year - 1, 12
    return year, month - 1


def _prior_year_filter(year: str) -> str:
    try:
        return str(int(year) - 1)
    except (TypeError, ValueError):
        return "All"


def resolve_comparison_context(
    df_raw: pd.DataFrame,
    *,
    year: str,
    month: str,
    period: str,
    client: str,
) -> ComparisonContext | None:
    """Resolve prior-period dataframe and comparison label for summary deltas."""
    if month != "All":
        month_num = MONTH_NAME_TO_NUM.get(month)
        if month_num is None:
            return None
        prior_month_num = month_num - 1 if month_num > 1 else 12
        prior_month = NUM_TO_MONTH_NAME[prior_month_num]
        prior_year = year
        if month_num == 1 and year != "All":
            prior_year = _prior_year_filter(year)
        df_prior = _apply_outbound_filters(
            df_raw,
            year=prior_year,
            month=prior_month,
            period=period,
            client=client,
        )
        return ComparisonContext("vs. prior month", df_prior)

    if period != "All":
        prior_period = PRIOR_QUARTER.get(period)
        if prior_period is None:
            return None
        prior_year = year
        if period == "Q1" and year != "All":
            prior_year = _prior_year_filter(year)
        df_prior = _apply_outbound_filters(
            df_raw,
            year=prior_year,
            month="All",
            period=prior_period,
            client=client,
        )
        return ComparisonContext("vs. prior quarter", df_prior)

    if year != "All":
        df_prior = _apply_outbound_filters(
            df_raw,
            year=_prior_year_filter(year),
            month="All",
            period="All",
            client=client,
        )
        return ComparisonContext("vs. prior year", df_prior)

    scoped = _apply_outbound_filters(
        df_raw,
        year="All",
        month="All",
        period="All",
        client=client,
    )
    latest = _latest_year_month(scoped)
    if latest is None:
        return None
    current_year, current_month = latest
    prior_year, prior_month = _prior_calendar_month(current_year, current_month)
    df_current_delta = _filter_year_month(scoped, current_year, current_month)
    df_prior = _filter_year_month(scoped, prior_year, prior_month)
    return ComparisonContext(
        "vs. prior month",
        df_prior,
        df_current_delta=df_current_delta,
    )


def build_outbound_summary_deltas(
    df_raw: pd.DataFrame,
    *,
    year: str,
    month: str,
    period: str,
    client: str,
    summary_current: dict[str, Any],
    calculate_summary,
) -> dict[str, dict[str, Any]]:
    """
    Build per-metric deltas for outbound summary cards.

    When all filters are All (Option A), card values remain historical while deltas
    compare the latest calendar month vs the prior month.
    """
    context = resolve_comparison_context(
        df_raw,
        year=year,
        month=month,
        period=period,
        client=client,
    )
    if context is None:
        return {key: _empty_delta() for key in SUMMARY_DELTA_METRICS}

    if context.df_current_delta is not None:
        summary_for_delta = (
            calculate_summary(context.df_current_delta)
            if not context.df_current_delta.empty
            else {key: 0 for key in SUMMARY_DELTA_METRICS}
        )
    else:
        summary_for_delta = summary_current

    summary_prior = (
        calculate_summary(context.df_prior)
        if not context.df_prior.empty
        else {key: 0 for key in SUMMARY_DELTA_METRICS}
    )

    return build_summary_deltas(summary_for_delta, summary_prior, context.comparison_label)
