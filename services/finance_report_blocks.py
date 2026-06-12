"""Bloques ordenados del informe Finances (mismo orden que la pantalla)."""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

import pandas as pd
from sqlalchemy.engine import Engine

from services.finance_commercial_charts import build_commercial_ytd_grouped_bar_figure
from services.finance_customer_summary import (
    build_customer_bl_distribution_frame,
    customer_bl_count_card_metrics,
    filter_customer_bl_analytics,
    load_customer_summary_source,
)
from services.finance_multisuser import build_services_summary_from_database
from services.finance_quickbooks_commercial_ytd import (
    build_commercial_ytd_by_bdm,
    commercial_bdm_card_metrics,
)
from services.finance_quotes import (
    compute_quotes_summary_metrics,
    filter_quotes_consolidated,
    load_quotes_consolidated_long,
)
from services.finance_services_summary import (
    bl_compliance_forecast_totals,
    budget_compliance_summary_totals,
)
from services.finance_business_days import compute_month_business_metrics
from services.finance_compliance_history import (
    build_ytd_executed_by_bl,
    build_ytd_pct_execution_by_bl,
)
from services.finance_ytd_charts import (
    build_ytd_bl_heatmap_export_figure,
    build_ytd_monthly_total_bar_figure,
)
from utils.formatters import format_number

ProgressCallback = Callable[[str], None]


def _report(progress: ProgressCallback | None, message: str) -> None:
    if progress is not None:
        try:
            progress(message)
        except Exception:
            pass

ReportBlockKind = Literal[
    "title",
    "subtitle",
    "section",
    "note",
    "page_break",
    "kpis",
    "figure",
]


@dataclass(frozen=True)
class ReportBlock:
    kind: ReportBlockKind
    payload: Any
    figure_height_ratio: float = 0.45


def _period_label(year: int, month: int) -> str:
    return f"{calendar.month_name[month]} {year}"


def _budget_kpis(
    pivot: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
) -> list[tuple[str, str]]:
    totals = budget_compliance_summary_totals(pivot)
    forecast = bl_compliance_forecast_totals(
        pivot,
        work_days=work_days,
        cutoff_days=cutoff_days,
    )
    return [
        ("TOTAL BUDGET", format_number(totals["total_budget"], decimals=0)),
        ("TOTAL INVOICED", format_number(totals["total_invoiced"], decimals=0)),
        ("TOTAL IN PROGRESS", format_number(totals["total_in_progress"], decimals=0)),
        ("TOTAL EXECUTED", format_number(totals["total_executed"], decimals=0)),
        ("COMPL. %", f"{format_number(totals['compliance'] * 100, decimals=2)}%"),
        ("CLOSING FORECAST", format_number(forecast["closing_forecast"], decimals=0)),
        (
            "% COMPL. FORECAST",
            f"{format_number(forecast['compliance_forecast_pct'], decimals=2)}%",
        ),
    ]


def _quotes_kpis(metrics) -> list[tuple[str, str]]:
    return [
        ("QUOTES", str(metrics.quote_count)),
        ("TOTAL QUOTED", format_number(metrics.total_rate, decimals=0)),
        ("TOTAL COST", format_number(metrics.total_cost, decimals=0)),
        ("TOTAL PROFIT", format_number(metrics.total_profit, decimals=0)),
        ("% SUCCESS RATE", f"{metrics.success_rate_pct:.1f}%"),
        ("WON", str(metrics.won_count)),
        ("PENDING", str(metrics.pending_count)),
        ("LOST", str(metrics.lost_count)),
    ]


def _commercial_bdm_kpis(card_metrics: pd.DataFrame) -> list[tuple[str, str]]:
    if card_metrics.empty:
        return []
    kpis: list[tuple[str, str]] = []
    for bdm, row in card_metrics.iterrows():
        label = str(bdm)
        value = format_number(float(row["ytd_total"]), decimals=0)
        growth = row.get("avg_growth_pct")
        if growth is not None and not (isinstance(growth, float) and pd.isna(growth)):
            value = f"{value} · Avg growth {float(growth):+.1f}%"
        kpis.append((label, value))
    return kpis


def _append_section(blocks: list[ReportBlock], title: str) -> None:
    blocks.append(ReportBlock("page_break", None))
    blocks.append(ReportBlock("section", title))


def build_finance_presentation_blocks(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    summary: Any = None,
    progress: ProgressCallback | None = None,
) -> list[ReportBlock]:
    """
    Bloques para PowerPoint: KPIs y gráficas Plotly (sin tablas ni detalle FILES).

    Sigue el orden de la pantalla: Budget Compliance, YTD, Commercial, Customers, Quotes.

    ``summary`` permite reutilizar un ``ServicesSummaryResult`` ya cargado en la
    pantalla (evita reconsultar PostgreSQL). ``progress`` recibe mensajes de avance.
    """
    blocks: list[ReportBlock] = []
    period_label = _period_label(year, month)
    blocks.append(ReportBlock("title", "Financial Analysis"))
    blocks.append(ReportBlock("subtitle", period_label))

    pivot = None
    if summary is not None:
        pivot = getattr(summary, "matrix", None)
    else:
        _report(progress, "Loading Budget Compliance…")
        try:
            summary = build_services_summary_from_database(
                year=year, month=month, eng=eng
            )
            if summary is not None:
                pivot = summary.matrix
        except Exception:
            pivot = None

    metrics = compute_month_business_metrics(year, month)
    forecast_totals = None
    if pivot is not None and not pivot.empty:
        forecast_totals = bl_compliance_forecast_totals(
            pivot,
            work_days=metrics.work_days,
            cutoff_days=metrics.cutoff_days,
        )

    # --- BUDGET COMPLIANCE ---
    if pivot is not None and not pivot.empty:
        _append_section(blocks, "BUDGET COMPLIANCE")
        blocks.append(
            ReportBlock(
                "kpis",
                _budget_kpis(
                    pivot,
                    work_days=metrics.work_days,
                    cutoff_days=metrics.cutoff_days,
                ),
            )
        )

    _report(progress, "Building YTD charts…")
    ytd = build_ytd_executed_by_bl(year, month)
    if not ytd.empty:
        if not any(block.payload == "BUDGET COMPLIANCE" for block in blocks if block.kind == "section"):
            _append_section(blocks, "BUDGET COMPLIANCE")
        blocks.append(ReportBlock("section", "Monthly Accumulated (YTD)"))
        ytd_pct = build_ytd_pct_execution_by_bl(year, month)
        total_fig = build_ytd_monthly_total_bar_figure(
            ytd,
            year=year,
            analysis_month=month,
            analysis_closing_forecast=(
                forecast_totals["closing_forecast"] if forecast_totals else None
            ),
            analysis_compliance_forecast_pct=(
                forecast_totals["compliance_forecast_pct"] if forecast_totals else None
            ),
        )
        if total_fig is not None:
            blocks.append(ReportBlock("figure", total_fig, figure_height_ratio=0.42))
        heat_fig = build_ytd_bl_heatmap_export_figure(
            ytd,
            ytd_pct=ytd_pct,
            title="Invoiced by business line",
        )
        if heat_fig is not None:
            blocks.append(ReportBlock("figure", heat_fig, figure_height_ratio=0.58))
    elif pivot is None or pivot.empty:
        _append_section(blocks, "BUDGET COMPLIANCE")
        blocks.append(
            ReportBlock(
                "note",
                f"No Budget Compliance data for {period_label}.",
            )
        )

    # --- COMMERCIAL PERFORMANCE YTD ---
    _report(progress, "Building Commercial YTD…")
    commercial_ytd = build_commercial_ytd_by_bdm(year, month)
    if not commercial_ytd.empty:
        _append_section(blocks, "COMMERCIAL PERFORMANCE YTD")
        card_metrics = commercial_bdm_card_metrics(commercial_ytd, through_month=month)
        bdm_kpis = _commercial_bdm_kpis(card_metrics)
        if bdm_kpis:
            blocks.append(ReportBlock("kpis", bdm_kpis))
        commercial_fig = build_commercial_ytd_grouped_bar_figure(
            commercial_ytd,
            year=year,
            through_month=month,
            for_print=True,
        )
        if commercial_fig is not None:
            blocks.append(ReportBlock("figure", commercial_fig, figure_height_ratio=0.45))

    # --- CUSTOMERS SUMMARY ---
    try:
        customer_source = load_customer_summary_source()
    except Exception:
        customer_source = pd.DataFrame()
    if not customer_source.empty:
        filtered_cards = filter_customer_bl_analytics(
            customer_source,
            year=year,
            month=month,
            bdm="All",
            customer="All",
            business_line="All",
        )
        distribution_df = build_customer_bl_distribution_frame(filtered_cards)
        card_metrics = customer_bl_count_card_metrics(distribution_df)
        if not card_metrics.empty:
            _append_section(blocks, "CUSTOMERS SUMMARY")
            blocks.append(
                ReportBlock(
                    "kpis",
                    [(str(idx), str(int(card_metrics.loc[idx]))) for idx in card_metrics.index],
                )
            )

    # --- QUOTES ---
    try:
        quotes_df = load_quotes_consolidated_long(eng=eng)
    except Exception:
        quotes_df = pd.DataFrame()
    if not quotes_df.empty:
        filtered_quotes = filter_quotes_consolidated(
            quotes_df,
            business_line="All",
            year=year,
            month=month,
            customer="All",
            bdm="All",
        )
        if not filtered_quotes.empty:
            _append_section(blocks, "QUOTES")
            quote_metrics = compute_quotes_summary_metrics(filtered_quotes)
            blocks.append(ReportBlock("kpis", _quotes_kpis(quote_metrics)))

    if not any(block.kind in {"figure", "kpis"} for block in blocks):
        blocks.append(
            ReportBlock(
                "note",
                "No chart or KPI data available for this period. Run Analysis first.",
            )
        )

    return blocks


# Alias para compatibilidad con imports antiguos
build_finance_visual_report_blocks = build_finance_presentation_blocks
