"""Helpers de UI para la sección QUOTES en Finances."""

from __future__ import annotations

import calendar

import pandas as pd

from services.finance_compliance_history import (
    build_ytd_executed_analysis_table,
    ytd_executed_growth_table_for_display,
)
from services.finance_newcustomer_gauges import card_ranking_colors
from services.finance_quickapp_quotes_analytics import (
    _QUOTES_BL_ORDER,
    filter_quickapp_quotes_analytics,
)

_COL_TOTAL_INVOICE = "Total Invoice Value"

_STATUS_CARD_ORDER: tuple[str, ...] = ("WON", "QUOTED", "PENDING_RATE")


def _month_label(year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


def _normalize_status_key(status: str) -> str:
    return str(status or "").strip().upper().replace(" ", "_")


def _status_card_label(status: str) -> str:
    key = _normalize_status_key(status)
    if key == "PENDING_RATE":
        return "PENDING RATE"
    return key.replace("_", " ")


def _quotes_status_display_order(statuses: list[str]) -> list[str]:
    normalized_map = {_normalize_status_key(status): status for status in statuses}
    ordered: list[str] = []
    for key in _STATUS_CARD_ORDER:
        if key in normalized_map:
            ordered.append(normalized_map[key])
    for status in sorted(statuses, key=lambda item: str(item)):
        if _normalize_status_key(status) not in _STATUS_CARD_ORDER:
            ordered.append(status)
    return ordered


def _sort_bl_labels(labels: list[str]) -> list[str]:
    rank = {name: idx for idx, name in enumerate(_QUOTES_BL_ORDER)}
    return sorted(labels, key=lambda item: (rank.get(item, len(rank)), item))


def build_quotes_bl_ytd_value_matrix(
    df: pd.DataFrame,
    *,
    year: int,
    through_month: int,
) -> pd.DataFrame:
    """Matriz ancha BL × mes con valor total invoice (todas las cotizaciones)."""
    if df is None or df.empty:
        return pd.DataFrame()

    filtered = df[
        (df["year"].astype(int) == int(year))
        & (df["month"].astype(int) <= int(through_month))
    ].copy()
    if filtered.empty:
        return pd.DataFrame()

    grouped = (
        filtered.groupby(["bl", "month"], as_index=False)["quotation_total_invoice_value"]
        .sum()
        .reset_index(drop=True)
    )
    bl_labels = _sort_bl_labels(grouped["bl"].astype(str).unique().tolist())
    rows: list[dict[str, object]] = []
    for bl in bl_labels:
        bl_rows = grouped[grouped["bl"].astype(str) == bl]
        row: dict[str, object] = {"BL": bl}
        for month in range(1, int(through_month) + 1):
            month_rows = bl_rows[bl_rows["month"].astype(int) == month]
            value = (
                float(month_rows.iloc[0]["quotation_total_invoice_value"])
                if not month_rows.empty
                else 0.0
            )
            row[_month_label(int(year), month)] = value
        rows.append(row)
    return pd.DataFrame(rows)


def build_quotes_bl_ytd_growth_table(
    df: pd.DataFrame,
    *,
    year: int,
    through_month: int,
) -> pd.DataFrame:
    """Tabla BL con montos históricos, Δ% MoM y promedio previo al mes de Analysis."""
    ytd = build_quotes_bl_ytd_value_matrix(df, year=year, through_month=through_month)
    if ytd.empty:
        return pd.DataFrame()
    return build_ytd_executed_analysis_table(ytd)


def quotes_bl_ytd_growth_table_for_display(table: pd.DataFrame) -> pd.DataFrame:
    return ytd_executed_growth_table_for_display(table)


def build_quotes_analysis_month_pivot(
    df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    """Matriz BL × quotation_status (conteo) + total invoice por fila (mes de Analysis)."""
    filtered = filter_quickapp_quotes_analytics(df, year=int(year), month=int(month))
    if filtered.empty:
        return pd.DataFrame()

    grouped = (
        filtered.groupby(["bl", "quotation_status"], as_index=False)[
            ["quote_count", "quotation_total_invoice_value"]
        ]
        .sum()
        .reset_index(drop=True)
    )
    status_cols = _quotes_status_display_order(
        grouped["quotation_status"].astype(str).tolist()
    )
    bl_labels = _sort_bl_labels(grouped["bl"].astype(str).unique().tolist())

    rows: list[dict[str, object]] = []
    for bl in bl_labels:
        bl_rows = grouped[grouped["bl"].astype(str) == bl]
        row: dict[str, object] = {"BL": bl}
        invoice_total = 0.0
        for status in status_cols:
            status_rows = bl_rows[bl_rows["quotation_status"].astype(str) == status]
            count = (
                int(status_rows.iloc[0]["quote_count"])
                if not status_rows.empty
                else 0
            )
            row[status] = count
            if not status_rows.empty:
                invoice_total += float(status_rows.iloc[0]["quotation_total_invoice_value"])
        row[_COL_TOTAL_INVOICE] = invoice_total
        rows.append(row)

    if not rows:
        return pd.DataFrame()

    pivot = pd.DataFrame(rows)
    total_row: dict[str, object] = {"BL": "TOTAL"}
    for status in status_cols:
        total_row[status] = int(pd.to_numeric(pivot[status], errors="coerce").fillna(0).sum())
    total_row[_COL_TOTAL_INVOICE] = float(
        pd.to_numeric(pivot[_COL_TOTAL_INVOICE], errors="coerce").fillna(0).sum()
    )
    return pd.concat([pivot, pd.DataFrame([total_row])], ignore_index=True)


def quotes_analysis_month_pivot_for_display(pivot: pd.DataFrame) -> pd.DataFrame:
    """Formato de montos enteros (estilo Budget Compliance)."""
    from utils.formatters import format_number

    if pivot is None or pivot.empty:
        return pivot

    display = pivot.copy()
    for col in display.columns:
        if col == "BL":
            continue
        display[col] = display[col].map(
            lambda value: format_number(float(value or 0), decimals=0)
        )
    return display


def build_quotes_won_monthly_history(df: pd.DataFrame) -> pd.DataFrame:
    """Serie mensual histórica de cotizaciones WON (conteo y valor invoice)."""
    if df is None or df.empty:
        return pd.DataFrame(
            columns=[
                "year",
                "month",
                "period_label",
                "quote_count",
                "quotation_total_invoice_value",
            ]
        )

    won = df[df["quotation_status"].astype(str).str.strip().str.upper() == "WON"].copy()
    if won.empty:
        return pd.DataFrame(
            columns=[
                "year",
                "month",
                "period_label",
                "quote_count",
                "quotation_total_invoice_value",
            ]
        )

    grouped = (
        won.groupby(["year", "month"], as_index=False)[
            ["quote_count", "quotation_total_invoice_value"]
        ]
        .sum()
        .sort_values(["year", "month"], kind="stable")
        .reset_index(drop=True)
    )
    grouped["period_label"] = grouped.apply(
        lambda row: f"{calendar.month_abbr[int(row['month'])]} {int(row['year'])}",
        axis=1,
    )
    grouped["quote_count"] = grouped["quote_count"].astype(int)
    grouped["quotation_total_invoice_value"] = pd.to_numeric(
        grouped["quotation_total_invoice_value"],
        errors="coerce",
    ).fillna(0.0)
    return grouped[
        [
            "year",
            "month",
            "period_label",
            "quote_count",
            "quotation_total_invoice_value",
        ]
    ]


def build_quotes_status_display_cards(
    df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, str]]:
    """
    Tarjetas por estado: QTY + %, valor + %; al final totales en blanco.

    Orden: WON, QUOTED, PENDING RATE. Colores compartidos entre QTY y $ por estado.
    """
    from utils.formatters import format_number

    filtered = filter_quickapp_quotes_analytics(df, year=int(year), month=int(month))
    if filtered.empty:
        return []

    grouped = (
        filtered.groupby("quotation_status", as_index=False)[
            ["quote_count", "quotation_total_invoice_value"]
        ]
        .sum()
        .reset_index(drop=True)
    )
    grouped["quotation_status"] = grouped["quotation_status"].astype(str).str.strip()
    status_order = _quotes_status_display_order(grouped["quotation_status"].tolist())
    by_status = {str(row["quotation_status"]): row for _, row in grouped.iterrows()}

    total_count = int(grouped["quote_count"].sum())
    total_invoice = float(grouped["quotation_total_invoice_value"].sum())

    value_series = pd.Series(
        {
            status: float(by_status[status]["quotation_total_invoice_value"])
            for status in status_order
            if status in by_status
        }
    )
    value_colors = card_ranking_colors(value_series)

    specs: list[dict[str, str]] = []
    for status in status_order:
        row = by_status.get(status)
        if row is None:
            continue
        count = int(row["quote_count"])
        invoice = float(row["quotation_total_invoice_value"])
        count_pct = (count / total_count * 100.0) if total_count else 0.0
        invoice_pct = (invoice / total_invoice * 100.0) if total_invoice else 0.0
        label = _status_card_label(status)
        accent = value_colors.get(status, "#FDD402")
        specs.append(
            {
                "title": f"QTY {label}",
                "value": format_number(count, decimals=0),
                "subtitle": f"{count_pct:.1f}% of total quotes",
                "accent_color": accent,
            }
        )
        specs.append(
            {
                "title": f"$ {label}",
                "value": f"$ {format_number(invoice, decimals=0)}",
                "subtitle": f"{invoice_pct:.1f}% of total value",
                "accent_color": accent,
            }
        )

    specs.append(
        {
            "title": "TOTAL QUOTES",
            "value": format_number(total_count, decimals=0),
            "subtitle": "100.0% of total quotes",
            "accent_color": "#FFFFFF",
        }
    )
    specs.append(
        {
            "title": "TOTAL VALUE",
            "value": f"$ {format_number(total_invoice, decimals=0)}",
            "subtitle": "100.0% of total value",
            "accent_color": "#FFFFFF",
        }
    )
    return specs
