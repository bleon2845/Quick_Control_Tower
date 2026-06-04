"""Histórico YTD desde quickbooks_analytics y alertas de crecimiento."""

from __future__ import annotations

import calendar

import pandas as pd

from services.finance_bl_lines import INCOME_ROWS, normalize_bl_name
from services.finance_quickbooks_analytics import load_facturado_analytics_long
from utils.formatters import format_number


def _month_label(year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


def _numeric_cell(value: object) -> float:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def build_ytd_executed_by_bl(
    year: int,
    through_month: int,
) -> pd.DataFrame:
    """
    Matriz ancha: filas BL, columnas mes.
    Valores mensuales desde ``quickbooks_analytics.facturado`` (QuickBooks).
    """
    long_df = load_facturado_analytics_long()
    if long_df.empty:
        return pd.DataFrame()

    working = long_df.copy()
    working["BL"] = working["BL"].map(normalize_bl_name)
    filtered = working[
        (working["YEAR"] == int(year)) & (working["MONTH"] <= int(through_month))
    ]

    columns: list[str] = []
    data: dict[str, list[float]] = {bl: [] for bl in INCOME_ROWS}

    for month in range(1, through_month + 1):
        label = _month_label(year, month)
        columns.append(label)
        month_slice = filtered[filtered["MONTH"] == month]
        for bl in INCOME_ROWS:
            bl_rows = month_slice[month_slice["BL"] == bl]
            if bl_rows.empty:
                data[bl].append(0.0)
            else:
                data[bl].append(float(bl_rows["FACTURADO"].sum()))

    out = pd.DataFrame(data, index=columns).T
    out.index.name = "BL"
    return out.reset_index()


def ytd_executed_for_display(ytd: pd.DataFrame) -> pd.DataFrame:
    if ytd.empty:
        return ytd
    display = ytd.copy()
    value_cols = [c for c in display.columns if c != "BL"]
    for col in value_cols:
        display[col] = display[col].map(
            lambda v: format_number(_numeric_cell(v), decimals=0)
        )
    return display


def ytd_executed_long_for_chart(ytd: pd.DataFrame) -> pd.DataFrame:
    """Formato largo: Month, BL, Executed (numérico)."""
    if ytd.empty:
        return pd.DataFrame(columns=["Month", "BL", "Executed"])
    value_cols = [c for c in ytd.columns if c != "BL"]
    long_df = ytd.melt(
        id_vars=["BL"],
        value_vars=value_cols,
        var_name="Month",
        value_name="Executed",
    )
    long_df["Executed"] = long_df["Executed"].map(_numeric_cell)
    return long_df


def compliance_growth_alerts(
    ytd_numeric: pd.DataFrame,
    *,
    through_month: int,
    top_n: int = 3,
) -> tuple[list[str], list[str]]:
    """
    Devuelve (alertas YTD desde enero, alertas vs mes anterior).
    Basado en facturado mensual por BL desde quickbooks_analytics.
    """
    if ytd_numeric.empty or through_month < 1:
        return [], []

    value_cols = [c for c in ytd_numeric.columns if c != "BL"]
    if not value_cols:
        return [], []

    first_col = value_cols[0]
    last_col = value_cols[-1]

    ytd_rows: list[tuple[str, float]] = []
    mom_rows: list[tuple[str, float]] = []

    for _, row in ytd_numeric.iterrows():
        bl = str(row["BL"])
        start_val = _numeric_cell(row.get(first_col))
        end_val = _numeric_cell(row.get(last_col))
        ytd_delta = end_val - start_val
        if through_month > 1 and len(value_cols) >= 2:
            prev_col = value_cols[-2]
            prev_val = _numeric_cell(row.get(prev_col))
            mom_delta = end_val - prev_val
        else:
            mom_delta = end_val - start_val
        ytd_rows.append((bl, ytd_delta))
        mom_rows.append((bl, mom_delta))

    ytd_rows.sort(key=lambda x: x[1], reverse=True)
    mom_rows.sort(key=lambda x: x[1], reverse=True)

    def _format_alerts(rows: list[tuple[str, float]], *, prefix: str) -> list[str]:
        lines: list[str] = []
        for bl, delta in rows[:top_n]:
            if delta <= 0:
                continue
            lines.append(f"{prefix} **{bl}**: +{format_number(delta, decimals=0)}")
        return lines

    ytd_alerts = _format_alerts(
        ytd_rows,
        prefix="Since start of year",
    )
    mom_alerts = _format_alerts(
        mom_rows,
        prefix="Vs previous month",
    )
    return ytd_alerts, mom_alerts
