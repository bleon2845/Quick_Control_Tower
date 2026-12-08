"""Finance summary: YTD BL cards, budget compliance, quotes/customer KPI cards."""

from __future__ import annotations

from typing import Any

import pandas as pd

from qct.modules.finance.api import (
    budget_compliance_status,
    compliance_ranks,
    compliance_status_rows,
    growth_status,
    growth_status_rows,
)
from api.app.services.finance.cache_keys import filters_hash
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.response_cache import with_finance_cache
from services.finance_business_days import compute_month_business_metrics
from services.finance_closed_month import is_finance_month_closed
from services.finance_compliance_history import (
    build_ytd_executed_by_bl,
    ytd_bl_card_metrics,
    ytd_total_card_metrics,
)
from services.finance_customer_summary import (
    customer_bl_count_card_metrics,
    filter_customer_bl_analytics,
    load_customer_summary_source,
)
from services.finance_multisuser import attach_quickapp_details, build_services_summary_from_database
from services.finance_newcustomer_gauges import card_ranking_colors, newcustomer_bdm_card_metrics
from services.finance_quickapp_quotes_analytics import load_quickapp_quotes_analytics_dataframe
from services.finance_quickapp_quotes_display import build_quotes_status_display_cards
from services.finance_services_summary import (
    bl_compliance_forecast_totals,
    bl_compliance_summary_for_display,
    budget_compliance_summary_totals,
)
from services.finance_quickbooks_commercial_ytd import (
    build_commercial_ytd_by_bdm,
    commercial_bdm_card_metrics,
)
from services.finance_view_context import get_finance_refresh_token


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if pd.isna(number):
        return None
    return number


def _ytd_cards(year: int, month: int) -> dict[str, Any]:
    ytd = build_ytd_executed_by_bl(year, month)
    if ytd.empty:
        return {"ytdBlCards": [], "ytdTotal": None}

    bl_metrics = ytd_bl_card_metrics(ytd, through_month=month, year=year)
    total_metrics = ytd_total_card_metrics(ytd, year=year, through_month=month)
    rank_source = (
        pd.to_numeric(bl_metrics["accum_through_prev"], errors="coerce")
        if not bl_metrics.empty and "accum_through_prev" in bl_metrics.columns
        else pd.Series(dtype=float)
    )
    colors = card_ranking_colors(rank_source) if not rank_source.empty else {}
    compliance_values = [
        _optional_float(row.get("budget_compliance_pct")) for _, row in bl_metrics.iterrows()
    ]
    labels = [str(bl) for bl in bl_metrics.index]
    ranks = compliance_ranks(labels, compliance_values)

    cards = []
    for bl, row in bl_metrics.iterrows():
        compliance = _optional_float(row.get("budget_compliance_pct"))
        label = str(bl)
        cards.append(
            {
                "bl": label,
                "amount": float(row["accum_through_prev"]),
                "sharePct": float(row["participation_pct"]),
                "avgGrowthPct": _optional_float(row.get("avg_growth_pct")),
                "avgGrowthStatus": growth_status(_optional_float(row.get("avg_growth_pct"))),
                "budgetCompliancePct": compliance,
                "budgetComplianceStatus": budget_compliance_status(compliance),
                "complianceRank": ranks.get(label),
                "accentColor": colors.get(label, "#FDD402"),
            }
        )

    total_compliance = _optional_float(total_metrics.get("budget_compliance_pct"))
    return {
        "ytdBlCards": cards,
        "ytdTotal": {
            "amount": float(total_metrics["accum_through_prev"]),
            "avgGrowthPct": _optional_float(total_metrics.get("avg_growth_pct")),
            "avgGrowthStatus": growth_status(_optional_float(total_metrics.get("avg_growth_pct"))),
            "budgetCompliancePct": total_compliance,
            "budgetComplianceStatus": budget_compliance_status(total_compliance),
        },
    }


def _compliance_summary(year: int, month: int) -> dict[str, Any]:
    try:
        validation = build_services_summary_from_database(year=year, month=month)
    except Exception as exc:
        return {"compliance": None, "complianceGauges": None, "error": str(exc)}

    if validation is None or validation.matrix is None or validation.matrix.empty:
        return {"compliance": None, "complianceGauges": None}

    validation = attach_quickapp_details(validation, year=year, month=month)
    pivot = validation.matrix
    metrics = compute_month_business_metrics(year, month)
    month_closed = is_finance_month_closed(year, month)
    totals = budget_compliance_summary_totals(pivot, month_closed=month_closed)
    forecast = bl_compliance_forecast_totals(
        pivot,
        work_days=metrics.work_days,
        cutoff_days=metrics.cutoff_days,
        month_closed=month_closed,
        year=year,
        month=month,
    )

    return {
        "compliance": {
            "totalBudget": float(totals["total_budget"]),
            "totalInvoiced": float(totals["total_invoiced"]),
            "totalInProgress": float(totals["total_in_progress"]),
            "totalExecuted": float(totals["total_executed"]),
            "closingForecast": float(forecast["closing_forecast"]),
            "complianceForecastPct": float(forecast["compliance_forecast_pct"]),
            "monthClosed": month_closed,
        },
        "complianceGauges": {
            "workDays": metrics.work_days,
            "cutoffDays": metrics.cutoff_days,
            "remainingWorkDays": metrics.remaining_work_days,
            "pctExecution": round(metrics.pct_execution * 100, 2),
        },
        "complianceBlTable": _compliance_bl_table_payload(
            pivot,
            work_days=metrics.work_days,
            cutoff_days=metrics.cutoff_days,
            month_closed=month_closed,
            year=year,
            month=month,
        ),
    }


def _compliance_bl_table_payload(
    pivot: pd.DataFrame,
    *,
    work_days: int,
    cutoff_days: int,
    month_closed: bool = False,
    year: int | None = None,
    month: int | None = None,
) -> dict[str, Any]:
    display = bl_compliance_summary_for_display(
        pivot,
        work_days=work_days,
        cutoff_days=cutoff_days,
        month_closed=month_closed,
        year=year,
        month=month,
    )
    if display.empty:
        return {"columns": [], "rows": [], "growthStatus": [], "complianceStatus": []}

    columns = [str(c) for c in display.columns]
    rows: list[dict[str, str]] = []
    for _, row in display.iterrows():
        rows.append({str(k): "" if pd.isna(v) else str(v) for k, v in row.items()})

    return {
        "columns": columns,
        "rows": rows,
        "growthStatus": growth_status_rows(columns, rows),
        "complianceStatus": compliance_status_rows(columns, rows),
    }


def _quotes_cards(year: int, month: int) -> list[dict[str, str]]:
    try:
        df = load_quickapp_quotes_analytics_dataframe()
    except Exception:
        return []
    raw = build_quotes_status_display_cards(df, year=year, month=month)
    return [
        {
            "label": str(c.get("title", "")),
            "value": str(c.get("value", "")),
            "subtitle": str(c.get("subtitle", "")),
            "accentColor": str(c.get("accent_color", "#FDD402")),
        }
        for c in raw
    ]


def _customer_cards(params: FinanceFilterParams) -> list[dict[str, Any]]:
    try:
        source = load_customer_summary_source()
    except Exception:
        return []

    filtered = filter_customer_bl_analytics(
        source,
        year=params.year if params.business_line != "All" else None,
        month=params.month if params.business_line != "All" else None,
        bdm=params.bdm,
        customer=params.customer,
        business_line=params.business_line,
    )
    metrics = customer_bl_count_card_metrics(filtered)
    if metrics.empty:
        return []

    total = int(metrics.sum())
    colors = card_ranking_colors(metrics)
    cards = [{"label": "Total Customers", "value": str(total), "accentColor": "#FFFFFF"}]
    for label, count in metrics.items():
        cards.append(
            {
                "label": str(label),
                "value": str(int(count)),
                "accentColor": colors.get(str(label), "#FDD402"),
            }
        )
    return cards


def _commercial_bdm_cards(year: int, month: int) -> list[dict[str, Any]]:
    try:
        ytd = build_commercial_ytd_by_bdm(year, month, positive_only=True)
    except Exception:
        return []
    if ytd.empty:
        return []

    metrics = commercial_bdm_card_metrics(ytd, through_month=month)
    colors = card_ranking_colors(metrics["participation_pct"])
    cards: list[dict[str, Any]] = []
    for bdm, row in metrics.iterrows():
        cards.append(
            {
                "label": str(bdm),
                "amount": float(row["ytd_total"]),
                "avgMonthly": float(row["avg_monthly"]),
                "avgGrowthPct": _optional_float(row.get("avg_growth_pct")),
                "avgGrowthStatus": growth_status(_optional_float(row.get("avg_growth_pct"))),
                "accentColor": colors.get(str(bdm), "#FDD402"),
            }
        )
    return cards


def _newcustomer_bdm_cards(year: int, month: int) -> list[dict[str, Any]]:
    try:
        metrics = newcustomer_bdm_card_metrics(year, month)
    except Exception:
        return []
    if metrics.empty:
        return []

    colors = card_ranking_colors(metrics["participation_pct"])
    cards: list[dict[str, Any]] = []
    for bdm, row in metrics.iterrows():
        cards.append(
            {
                "label": str(bdm),
                "amount": float(row["accum_amount"]),
                "newCustomersCount": int(row["accum_count"]),
                "avgMonthlyAmount": float(row["avg_monthly_amount"]),
                "accentColor": colors.get(str(bdm), "#FDD402"),
            }
        )
    return cards


def build_finance_summary(params: FinanceFilterParams) -> dict[str, Any]:
    refresh_token = get_finance_refresh_token()
    params_hash = filters_hash(
        section="summary",
        year=str(params.year),
        month=str(params.month),
        bl=params.business_line,
    )

    def builder() -> dict[str, Any]:
        ytd = _ytd_cards(params.year, params.month)
        compliance_block = _compliance_summary(params.year, params.month)
        quotes = _quotes_cards(params.year, params.month)
        customers = _customer_cards(params)
        commercial = _commercial_bdm_cards(params.year, params.month)
        newCustomers = _newcustomer_bdm_cards(params.year, params.month)

        empty = not ytd["ytdBlCards"] and compliance_block.get("compliance") is None
        payload: dict[str, Any] = {
            "year": params.year,
            "month": params.month,
            "periodLabel": f"{params.month}/{params.year}",
            **ytd,
            **compliance_block,
            "quotesCards": quotes,
            "customerCards": customers,
            "commercialBdmCards": commercial,
            "newCustomerBdmCards": newCustomers,
            "empty": empty,
        }
        if empty:
            payload["message"] = (
                "No finance analytics for this period. Run Analysis in Finances settings or wait for ETL."
            )
        return payload

    return with_finance_cache(
        section="summary",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )
