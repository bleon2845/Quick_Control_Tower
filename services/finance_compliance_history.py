"""Histórico YTD desde quickbooks_analytics."""

from __future__ import annotations

import calendar

import pandas as pd

from services.finance_bl_lines import INCOME_ROWS, normalize_bl_name
from services.finance_budget import load_budget_for_period, load_budget_ytd_by_bl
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


def _filter_analytics_year(
    long_df: pd.DataFrame,
    *,
    year: int,
    through_month: int,
) -> pd.DataFrame:
    if long_df.empty:
        return long_df
    working = long_df.copy()
    working["BL"] = working["BL"].map(normalize_bl_name)
    return working[
        (working["YEAR"] == int(year)) & (working["MONTH"] <= int(through_month))
    ]


def _build_ytd_wide_matrix(
    filtered: pd.DataFrame,
    *,
    year: int,
    through_month: int,
    value_column: str,
    default_value: float | None = 0.0,
) -> pd.DataFrame:
    columns: list[str] = []
    data: dict[str, list[float | None]] = {bl: [] for bl in INCOME_ROWS}

    for month in range(1, through_month + 1):
        label = _month_label(year, month)
        columns.append(label)
        month_slice = filtered[filtered["MONTH"] == month]
        for bl in INCOME_ROWS:
            bl_rows = month_slice[month_slice["BL"] == bl]
            if bl_rows.empty:
                data[bl].append(default_value)
                continue
            if value_column == "FACTURADO":
                data[bl].append(float(bl_rows["FACTURADO"].sum()))
            else:
                values = bl_rows[value_column].dropna()
                data[bl].append(float(values.iloc[0]) if not values.empty else None)

    out = pd.DataFrame(data, index=columns).T
    out.index.name = "BL"
    return out.reset_index()


def build_ytd_executed_by_bl(
    year: int,
    through_month: int,
) -> pd.DataFrame:
    """
    Matriz ancha: filas BL, columnas mes.
    Valores mensuales desde ``quickbooks_analytics.facturado`` (QuickBooks).
    """
    long_df = load_facturado_analytics_long()
    filtered = _filter_analytics_year(long_df, year=year, through_month=through_month)
    if filtered.empty:
        return pd.DataFrame()
    return _build_ytd_wide_matrix(
        filtered,
        year=year,
        through_month=through_month,
        value_column="FACTURADO",
    )


def build_ytd_pct_execution_by_bl(
    year: int,
    through_month: int,
) -> pd.DataFrame:
    """
    Matriz ancha: % cumplimiento de presupuesto por BL/mes desde
    ``quickbooks_analytics.pct_execution`` (sin recalcular).
    """
    long_df = load_facturado_analytics_long()
    filtered = _filter_analytics_year(long_df, year=year, through_month=through_month)
    if filtered.empty:
        return pd.DataFrame()
    return _build_ytd_wide_matrix(
        filtered,
        year=year,
        through_month=through_month,
        value_column="PCT_EXECUTION",
        default_value=None,
    )


# Paleta alineada con Commercial Performance (mayor YTD → amarillo corporativo).
YTD_BL_PALETTE: tuple[str, ...] = (
    "#FDD402",
    "#70AD47",
    "#5B9BD5",
    "#ED7D31",
    "#4472C4",
    "#A5A5A5",
)

# Colores fijos por BL (heatmap YTD).
YTD_BL_COLORS: dict[str, str] = {
    "WH QUICK": "#2E7D32",
    "TRANSFER": "#F9A825",
    "DEDICATED": "#1565C0",
    "DRAYAGE": "#757575",
    "LTL": "#5E35B1",
    "FTL": "#E65100",
}


def ytd_month_order(ytd: pd.DataFrame) -> list[str]:
    return [c for c in ytd.columns if c != "BL"]


def ytd_bl_colors_for_palette(palette: dict[str, str]) -> dict[str, str]:
    """Color fijo por BL; fallback gris oscuro si falta la clave."""
    return {bl: palette.get(bl, "#424242") for bl in INCOME_ROWS}


def _month_number_from_label(label: str) -> int:
    token = str(label).split()[0]
    for month_idx in range(1, 13):
        if calendar.month_abbr[month_idx] == token:
            return month_idx
    return 1


def _monthly_total_budget(year: int, month: int) -> float:
    budgets = load_budget_for_period(year=year, month=month)
    return sum(float(v or 0) for v in budgets.values())


def ytd_monthly_invoiced_totals(
    ytd: pd.DataFrame,
    *,
    year: int | None = None,
) -> pd.DataFrame:
    """Suma de invoiced por mes y % cumplimiento total vs presupuesto."""
    months = ytd_month_order(ytd)
    if not months or ytd.empty:
        return pd.DataFrame(columns=["Month", "Total Invoiced", "Compliance %"])

    invoiced_totals: list[float] = []
    compliance_pcts: list[float | None] = []
    for month_label in months:
        month_total = sum(
            _numeric_cell(row.get(month_label))
            for _, row in ytd.iterrows()
        )
        invoiced_totals.append(month_total)
        compliance: float | None = None
        if year is not None:
            month_num = _month_number_from_label(month_label)
            total_budget = _monthly_total_budget(int(year), month_num)
            if total_budget > 0:
                compliance = month_total / total_budget * 100.0
        compliance_pcts.append(compliance)

    return pd.DataFrame(
        {
            "Month": months,
            "Total Invoiced": invoiced_totals,
            "Compliance %": compliance_pcts,
        }
    )


def ytd_heatmap_matrix(
    ytd: pd.DataFrame,
    *,
    ytd_pct: pd.DataFrame | None = None,
) -> tuple[list[str], list[str], list[list[float]], list[list[float | None]]]:
    """Matriz BL × mes para heatmap (montos y % cumplimiento opcional)."""
    months = ytd_month_order(ytd)
    bl_labels: list[str] = []
    z_matrix: list[list[float]] = []
    pct_matrix: list[list[float | None]] = []
    for bl in INCOME_ROWS:
        bl_rows = ytd[ytd["BL"] == bl]
        if bl_rows.empty:
            continue
        row = bl_rows.iloc[0]
        values = [_numeric_cell(row.get(month)) for month in months]
        if not any(values):
            continue
        pcts: list[float | None] = []
        if ytd_pct is not None and not ytd_pct.empty:
            pct_rows = ytd_pct[ytd_pct["BL"] == bl]
            if not pct_rows.empty:
                pct_row = pct_rows.iloc[0]
                for month in months:
                    raw = pct_row.get(month)
                    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
                        pcts.append(None)
                    else:
                        pcts.append(float(raw))
            else:
                pcts = [None] * len(months)
        else:
            pcts = [None] * len(months)
        bl_labels.append(bl)
        z_matrix.append(values)
        pct_matrix.append(pcts)
    return bl_labels, months, z_matrix, pct_matrix


def ytd_bl_color_map(ytd: pd.DataFrame) -> dict[str, str]:
    """Asigna color por BL según total YTD (mayor facturado = amarillo)."""
    value_cols = [c for c in ytd.columns if c != "BL"]
    totals: dict[str, float] = {}
    for _, row in ytd.iterrows():
        bl = str(row["BL"])
        totals[bl] = sum(_numeric_cell(row.get(col)) for col in value_cols)

    ranked = sorted(totals.keys(), key=lambda bl: totals[bl], reverse=True)
    palette = YTD_BL_PALETTE
    return {
        bl: palette[min(index, len(palette) - 1)]
        for index, bl in enumerate(ranked)
    }


def _average_growth_before_analysis(values: list[float]) -> float | None:
    """Promedio de Δ% MoM desde el 2.º mes hasta el mes anterior al de Analysis."""
    if len(values) < 2:
        return None
    pcts: list[float] = []
    for idx in range(1, len(values) - 1):
        pct = _pct_change(values[idx], values[idx - 1])
        if pct is not None:
            pcts.append(pct)
    if not pcts:
        return None
    return sum(pcts) / len(pcts)


def apply_analysis_month_ytd_overlay(
    ytd: pd.DataFrame,
    *,
    closing_by_bl: dict[str, float],
    compliance_pct_by_bl: dict[str, float] | None = None,
    ytd_pct: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """
    Sustituye el último mes (mes de análisis) por CLOSING FORECAST por BL.

    Los montos provienen de la columna CLOSING FORECAST de Budget Compliance;
    los % opcionales de % COMPLIANCE FORECAST.
    """
    if ytd.empty or not closing_by_bl:
        return ytd, ytd_pct

    value_cols = [c for c in ytd.columns if c != "BL"]
    if not value_cols:
        return ytd, ytd_pct

    analysis_col = value_cols[-1]
    out = ytd.copy()
    for idx, row in out.iterrows():
        bl = str(row["BL"])
        if bl in closing_by_bl:
            out.at[idx, analysis_col] = closing_by_bl[bl]

    if (
        ytd_pct is None
        or ytd_pct.empty
        or not compliance_pct_by_bl
        or analysis_col not in ytd_pct.columns
    ):
        return out, ytd_pct

    out_pct = ytd_pct.copy()
    for idx, row in out_pct.iterrows():
        bl = str(row["BL"])
        if bl in compliance_pct_by_bl:
            out_pct.at[idx, analysis_col] = compliance_pct_by_bl[bl]
    return out, out_pct


def build_ytd_executed_analysis_table(ytd: pd.DataFrame) -> pd.DataFrame:
    """
    Tabla YTD con Δ% históricos, promedio de crecimiento previo al mes de Analysis
    y monto del mes actual (sin Δ% ni Pace).
    """
    if ytd.empty:
        return pd.DataFrame()

    value_cols = [c for c in ytd.columns if c != "BL"]
    if not value_cols:
        return pd.DataFrame()

    analysis_col = value_cols[-1]
    avg_col = "Avg Growth %"

    rows: list[dict[str, object]] = []
    for _, row in ytd.iterrows():
        out_row: dict[str, object] = {"BL": row["BL"]}
        values = [_numeric_cell(row.get(col)) for col in value_cols]

        for idx, col in enumerate(value_cols[:-1]):
            out_row[col] = values[idx]
            if idx > 0:
                out_row[f"{col} Δ%"] = _pct_change(values[idx], values[idx - 1])

        if len(values) > 1:
            out_row[avg_col] = _average_growth_before_analysis(values)
            out_row[analysis_col] = values[-1]
        else:
            out_row[value_cols[0]] = values[0]

        rows.append(out_row)

    result = pd.DataFrame(rows)
    ordered: list[str] = ["BL"]
    for idx, col in enumerate(value_cols[:-1]):
        ordered.append(col)
        if idx > 0:
            ordered.append(f"{col} Δ%")
    if len(value_cols) > 1:
        ordered.extend([avg_col, analysis_col])
    return result[[c for c in ordered if c in result.columns]]


def ytd_monthly_grand_totals(ytd: pd.DataFrame) -> list[float]:
    """Suma de facturación de todas las BL por mes (columnas YTD)."""
    value_cols = [c for c in ytd.columns if c != "BL"]
    return [
        sum(_numeric_cell(row.get(col)) for _, row in ytd.iterrows())
        for col in value_cols
    ]


def _budget_compliance_pct(invoiced: float, budget: float) -> float | None:
    if budget <= 0:
        return None
    return float(invoiced) / float(budget) * 100.0


def ytd_total_card_metrics(
    ytd: pd.DataFrame,
    *,
    year: int | None = None,
    through_month: int | None = None,
) -> dict[str, float | None]:
    """Métricas para la tarjeta TOTAL: acumulado hasta mes anterior y cumplimiento YTD."""
    monthly_totals = ytd_monthly_grand_totals(ytd)
    accum_prev = (
        float(sum(monthly_totals[:-1]))
        if len(monthly_totals) > 1
        else float(monthly_totals[0] if monthly_totals else 0.0)
    )
    invoiced_ytd = float(sum(monthly_totals))
    budget_ytd = 0.0
    if year is not None and through_month is not None:
        budget_ytd = sum(
            float(v or 0)
            for v in load_budget_ytd_by_bl(year=year, through_month=through_month).values()
        )
    return {
        "accum_through_prev": accum_prev,
        "avg_growth_pct": _average_growth_before_analysis(monthly_totals),
        "invoiced_ytd": invoiced_ytd,
        "budget_ytd": budget_ytd,
        "budget_compliance_pct": _budget_compliance_pct(invoiced_ytd, budget_ytd),
    }


def ytd_bl_card_metrics(
    ytd: pd.DataFrame,
    *,
    through_month: int,
    year: int | None = None,
) -> pd.DataFrame:
    """Métricas para tarjetas BL: total hasta mes anterior y cumplimiento vs budget YTD."""
    if ytd.empty:
        return pd.DataFrame()

    value_cols = [c for c in ytd.columns if c != "BL"]
    if not value_cols:
        return pd.DataFrame()

    analysis_table = build_ytd_executed_analysis_table(ytd)
    budgets = (
        load_budget_ytd_by_bl(year=year, through_month=through_month)
        if year is not None
        else {}
    )
    rows: list[dict[str, object]] = []

    for _, row in ytd.iterrows():
        bl = str(row["BL"])
        values = [_numeric_cell(row.get(col)) for col in value_cols]
        accum_prev = (
            float(sum(values[:-1]))
            if len(values) > 1
            else float(values[0] if values else 0.0)
        )
        invoiced_ytd = float(sum(values))
        budget_ytd = float(budgets.get(normalize_bl_name(bl), 0.0))

        avg_growth: float | None = None
        if not analysis_table.empty and "Avg Growth %" in analysis_table.columns:
            match = analysis_table.loc[analysis_table["BL"] == bl, "Avg Growth %"]
            if not match.empty:
                raw = match.iloc[0]
                if raw is not None and not (isinstance(raw, float) and pd.isna(raw)):
                    avg_growth = float(raw)

        rows.append(
            {
                "BL": bl,
                "accum_through_prev": accum_prev,
                "avg_growth_pct": avg_growth,
                "invoiced_ytd": invoiced_ytd,
                "budget_ytd": budget_ytd,
                "budget_compliance_pct": _budget_compliance_pct(invoiced_ytd, budget_ytd),
            }
        )

    metrics = pd.DataFrame(rows).set_index("BL")
    grand_total = float(metrics["accum_through_prev"].sum())
    if grand_total > 0:
        metrics["participation_pct"] = (
            metrics["accum_through_prev"] / grand_total * 100.0
        )
    else:
        metrics["participation_pct"] = 0.0
    return metrics.sort_values("accum_through_prev", ascending=False)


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


def _pct_change(current: float, previous: float) -> float | None:
    if previous == 0:
        if current == 0:
            return 0.0
        return None
    return (current - previous) / previous * 100.0


def _format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:+.1f}%"


def ytd_executed_growth_table_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table

    display = table.copy()
    for col in display.columns:
        if col == "BL":
            continue
        if col == "Avg Growth %" or col.endswith("Δ%"):
            display[col] = display[col].map(_format_pct)
        else:
            display[col] = display[col].map(
                lambda v: format_number(_numeric_cell(v), decimals=0)
            )
    return display
