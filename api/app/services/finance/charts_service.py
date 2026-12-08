"""Finance charts: YTD monthly total, BL heatmap, quotes won history, commercial/new customer."""

from __future__ import annotations

import calendar
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from qct.modules.finance.api import (
    closed_month_trend,
    growth_status_matrix,
    compliance_status_matrix,
    compliance_status_rows,
    growth_status_rows,
    quotes_won_history_payload,
    warehouse_series_fields,
)

from api.app.services.finance.cache_keys import filters_hash
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.response_cache import with_finance_cache
from services.finance_compliance_history import (
    apply_analysis_month_ytd_overlay,
    build_ytd_executed_analysis_table,
    build_ytd_executed_by_bl,
    build_ytd_pct_execution_by_bl,
    ytd_executed_growth_table_for_display,
    ytd_heatmap_matrix,
    ytd_monthly_invoiced_totals,
)
from services.finance_multisuser import build_services_summary_from_database
from services.finance_quickapp_quotes_analytics import load_quickapp_quotes_analytics_dataframe
from services.finance_quickapp_quotes_display import build_quotes_won_monthly_history
from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    build_commercial_ytd_by_bdm,
    commercial_ytd_long_for_grouped_chart,
)
from services.finance_quickbooks_newcustomer_summary import newcustomer_summary_long_for_chart
from services.finance_services_summary import bl_closing_forecast_by_bl, bl_compliance_forecast_totals
from services.finance_business_days import compute_month_business_metrics
from services.finance_closed_month import is_finance_month_closed
from services.finance_customer_summary import (
    align_customer_counts,
    align_heatmap_matrix,
    avg_revenue_matrix,
    build_customer_bl_count_heatmap,
    build_customer_count_heatmap,
    load_customer_summary_source,
)
from services.finance_view_context import get_finance_refresh_token
from services.finance_warehouse_billing import build_warehouse_billing_payload

_COMMERCIAL_PALETTE = (
    "#5B9BD5",
    "#70AD47",
    "#FDD402",
    "#ED7D31",
    "#A5A5A5",
    "#4472C4",
    "#264478",
    "#9E480E",
)


def _ytd_forecast_overlay(
    year: int,
    month: int,
) -> tuple[pd.DataFrame, pd.DataFrame | None, float | None, float | None]:
    """YTD matrices with CLOSING FORECAST / % COMPL. FORECAST on the analysis month."""
    ytd = build_ytd_executed_by_bl(year, month)
    if ytd.empty:
        return ytd, None, None, None

    ytd_pct = build_ytd_pct_execution_by_bl(year, month)
    forecast_closing: float | None = None
    forecast_pct: float | None = None
    try:
        validation = build_services_summary_from_database(year=year, month=month)
        if validation and validation.matrix is not None and not validation.matrix.empty:
            pivot = validation.matrix
            metrics = compute_month_business_metrics(year, month)
            month_closed = is_finance_month_closed(year, month)
            closing_by_bl, compliance_pct_by_bl = bl_closing_forecast_by_bl(
                pivot,
                work_days=metrics.work_days,
                cutoff_days=metrics.cutoff_days,
                month_closed=month_closed,
                year=year,
                month=month,
            )
            ytd, ytd_pct = apply_analysis_month_ytd_overlay(
                ytd,
                closing_by_bl=closing_by_bl,
                compliance_pct_by_bl=compliance_pct_by_bl,
                ytd_pct=ytd_pct,
            )
            forecast = bl_compliance_forecast_totals(
                pivot,
                work_days=metrics.work_days,
                cutoff_days=metrics.cutoff_days,
                month_closed=month_closed,
                year=year,
                month=month,
            )
            forecast_closing = forecast.get("closing_forecast")
            forecast_pct = forecast.get("compliance_forecast_pct")
    except Exception:
        pass

    return ytd, ytd_pct, forecast_closing, forecast_pct


_BOGOTA = ZoneInfo("America/Bogota")


def _finance_today() -> date:
    return datetime.now(_BOGOTA).date()


def _period_from_label(year: int, label: str, fallback_month: int) -> tuple[int, int]:
    parts = str(label).split()
    token = parts[0] if parts else ""
    period_year = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else year
    for month_idx in range(1, 13):
        if calendar.month_abbr[month_idx] == token:
            return period_year, month_idx
    return year, fallback_month


def _ytd_monthly_chart(year: int, month: int) -> dict[str, Any]:
    ytd, _, forecast_closing, forecast_pct = _ytd_forecast_overlay(year, month)
    if ytd.empty:
        return {"months": [], "invoiced": [], "compliancePct": [], "trend": [], "forecast": []}

    totals = ytd_monthly_invoiced_totals(ytd, year=year)
    months = totals["Month"].tolist()
    invoiced = [float(v or 0) for v in totals["Total Invoiced"].tolist()]
    compliance = [
        float(v) if v is not None and not (isinstance(v, float) and pd.isna(v)) else None
        for v in totals["Compliance %"].tolist()
    ]
    periods = [
        _period_from_label(year, str(label), index + 1)
        for index, label in enumerate(months)
    ]
    trend = closed_month_trend(invoiced, periods, today=_finance_today())

    forecast_vals: list[float | None] = [None] * len(months)
    if forecast_closing is not None and months:
        forecast_vals[-1] = float(forecast_closing)
    if forecast_pct is not None and months:
        compliance[-1] = float(forecast_pct)

    return {
        "months": months,
        "invoiced": invoiced,
        "compliancePct": compliance,
        "trend": trend,
        "forecast": forecast_vals,
    }


def _ytd_executed_table_payload(year: int, month: int) -> dict[str, Any]:
    ytd = build_ytd_executed_by_bl(year, month)
    if ytd.empty:
        return {"columns": [], "rows": [], "growthStatus": [], "complianceStatus": []}

    analysis_table = build_ytd_executed_analysis_table(ytd)
    display = ytd_executed_growth_table_for_display(analysis_table)
    if display.empty:
        return {"columns": [], "rows": [], "growthStatus": [], "complianceStatus": []}

    columns = [str(col) for col in display.columns]
    rows: list[dict[str, str]] = []
    for _, row in display.iterrows():
        rows.append(
            {
                col: "" if pd.isna(row[col]) else str(row[col])
                for col in columns
            }
        )
    numeric_rows = [
        {str(col): row[col] for col in analysis_table.columns}
        for _, row in analysis_table.iterrows()
    ]

    return {
        "columns": columns,
        "rows": rows,
        "growthStatus": growth_status_rows(columns, rows, numeric_rows=numeric_rows),
        "complianceStatus": compliance_status_rows(columns, rows, numeric_rows=numeric_rows),
    }


def _customer_summary_frame() -> pd.DataFrame:
    try:
        return load_customer_summary_source()
    except Exception:
        return pd.DataFrame()


def _customer_count_heatmap_data(
    year: int,
    month: int,
    source: pd.DataFrame | None = None,
) -> tuple[list[str], list[str], list[list[int]], list[list[float | None]], list[list[float]]]:
    frame = source if source is not None else _customer_summary_frame()
    if frame.empty:
        return [], [], [], [], []
    return build_customer_count_heatmap(frame, year=year, through_month=month)


def _ytd_heatmap_chart(
    year: int,
    month: int,
    count_payload: tuple[list[str], list[str], list[list[int]], list[list[float | None]], list[list[float]]],
) -> dict[str, Any]:
    count_bls, count_months, count_matrix, _, amount_matrix = count_payload
    ytd, ytd_pct, _, _ = _ytd_forecast_overlay(year, month)
    if ytd.empty:
        return {
            "blLabels": [],
            "months": [],
            "values": [],
            "pctValues": [],
            "complianceStatus": [],
            "customerCounts": [],
            "avgRevenue": [],
        }

    bl_labels, months, z_matrix, pct_matrix = ytd_heatmap_matrix(ytd, ytd_pct=ytd_pct)
    customer_counts = align_customer_counts(
        bl_labels=bl_labels,
        months=months,
        count_bls=count_bls,
        count_months=count_months,
        count_matrix=count_matrix,
    )
    aligned_amounts = align_heatmap_matrix(
        bl_labels=bl_labels,
        months=months,
        source_bls=count_bls,
        source_months=count_months,
        matrix=amount_matrix,
    )
    return {
        "blLabels": bl_labels,
        "months": months,
        "values": z_matrix,
        "pctValues": pct_matrix,
        "complianceStatus": compliance_status_matrix(pct_matrix),
        "customerCounts": customer_counts,
        "avgRevenue": avg_revenue_matrix(aligned_amounts, customer_counts),
    }


def _customer_bl_heatmap_chart(
    year: int,
    month: int,
    source: pd.DataFrame | None = None,
) -> dict[str, Any]:
    frame = source if source is not None else _customer_summary_frame()
    if frame.empty:
        return {
            "blLabels": [],
            "months": [],
            "values": [],
            "growthPctValues": [],
            "growthStatusValues": [],
        }
    labels, months, counts, growth = build_customer_bl_count_heatmap(
        frame, year=year, through_month=month
    )
    if not labels:
        return {
            "blLabels": [],
            "months": months,
            "values": [],
            "growthPctValues": [],
            "growthStatusValues": [],
        }
    return {
        "blLabels": labels,
        "months": months,
        "values": counts,
        "growthPctValues": growth,
        "growthStatusValues": growth_status_matrix(growth),
    }


def _bdm_grouped_bar_payload(
    long_df: pd.DataFrame,
    *,
    month_order: list[str],
    bdm_col: str = COL_COMMERCIAL,
    amount_col: str = "Amount",
    count_col: str | None = None,
) -> dict[str, Any]:
    if long_df.empty:
        return {"months": month_order, "series": []}

    bdms = sorted({str(v) for v in long_df[bdm_col].dropna().unique()})
    series: list[dict[str, Any]] = []
    for idx, bdm in enumerate(bdms):
        subset = long_df[long_df[bdm_col].astype(str) == bdm]
        data: list[float] = []
        counts: list[int] | None = [] if count_col else None
        for month_label in month_order:
            month_rows = subset[subset["Month"] == month_label]
            if month_rows.empty:
                data.append(0.0)
                if counts is not None:
                    counts.append(0)
                continue
            amount_k = float(month_rows[amount_col].sum()) / 1000.0
            data.append(round(amount_k, 1))
            if counts is not None and count_col:
                counts.append(int(month_rows[count_col].sum()))
        item: dict[str, Any] = {
            "name": bdm,
            "data": data,
            "color": _COMMERCIAL_PALETTE[idx % len(_COMMERCIAL_PALETTE)],
        }
        if counts is not None:
            item["customerCounts"] = counts
        series.append(item)
    return {"months": month_order, "series": series}


def _commercial_ytd_grouped_chart(year: int, month: int) -> dict[str, Any]:
    ytd = build_commercial_ytd_by_bdm(year, month, positive_only=True)
    month_order = [calendar.month_abbr[m] for m in range(1, month + 1)]
    if ytd.empty:
        return {"months": month_order, "series": []}
    long_df = commercial_ytd_long_for_grouped_chart(ytd, year=year)
    return _bdm_grouped_bar_payload(long_df, month_order=month_order)


def _newcustomer_ytd_grouped_chart(year: int, month: int) -> dict[str, Any]:
    month_order = [calendar.month_abbr[m] for m in range(1, month + 1)]
    long_df = newcustomer_summary_long_for_chart(year, month)
    if long_df.empty:
        return {"months": month_order, "series": []}
    return _bdm_grouped_bar_payload(
        long_df,
        month_order=month_order,
        count_col="NewCustomersCount",
    )


def _quotes_won_chart() -> dict[str, Any]:
    try:
        df = load_quickapp_quotes_analytics_dataframe()
    except Exception:
        return {"periods": [], "quoteCount": [], "invoiceValue": [], "trend": []}

    history = build_quotes_won_monthly_history(df)
    if history.empty:
        return {"periods": [], "quoteCount": [], "invoiceValue": [], "trend": []}

    quote_count = [int(v) for v in history["quote_count"].tolist()]
    periods = [
        (int(year), int(month))
        for year, month in zip(history["year"].tolist(), history["month"].tolist(), strict=True)
    ]
    return quotes_won_history_payload(
        history["period_label"].astype(str).tolist(),
        quote_count,
        [float(v) for v in history["quotation_total_invoice_value"].tolist()],
        periods,
        today=_finance_today(),
    )


def build_finance_charts(params: FinanceFilterParams) -> dict[str, Any]:
    refresh_token = get_finance_refresh_token()
    params_hash = filters_hash(
        section="charts",
        year=str(params.year),
        month=str(params.month),
        business_line=str(params.business_line),
        warehouse_client=str(params.warehouse_client),
    )

    def builder() -> dict[str, Any]:
        try:
            warehouse_billing = build_warehouse_billing_payload(
                params.year,
                params.month,
                business_line=params.business_line,
                warehouse_client=params.warehouse_client,
            )
        except Exception:
            warehouse_billing = {
                "visible": False,
                "phase": "I",
                "client": "BENECASA",
                "phaseNote": "",
                "clients": ["All"],
                "tariffLoaded": False,
                "month": {
                    "pallets": 0.0,
                    "billed": 0.0,
                    "asnLines": 0,
                    "missingSkuCount": 0,
                    "fee": None,
                    "receivingPallets": 0.0,
                    "receivingBilled": 0.0,
                    "receivingFee": None,
                    "storagePallets": 0.0,
                    "storageBilled": 0.0,
                    "locationLines": 0,
                    "storageMissingSkuCount": 0,
                    "storageFee": None,
                    "storageCapturedAt": None,
                    "outboundPallets": 0.0,
                    "outboundBilled": 0.0,
                    "orderLines": 0,
                    "outboundMissingParcelCount": 0,
                    "outboundFee": None,
                    "outboundRows": 0,
                    "receivingChangePct": None,
                    "storageChangePct": None,
                    "outboundChangePct": None,
                    "receivingTrend": [],
                    "storageTrend": [],
                    "outboundTrend": [],
                    **warehouse_series_fields(
                        receiving_change_pct=None,
                        storage_change_pct=None,
                        outbound_change_pct=None,
                        receiving_trend=[],
                        storage_trend=[],
                        outbound_trend=[],
                    ),
                },
                "ytdMonthly": {
                    "months": [],
                    "billed": [],
                    "pallets": [],
                    "receivingBilled": [],
                    "storageBilled": [],
                    "outboundBilled": [],
                    "receivingPallets": [],
                    "storagePallets": [],
                    "outboundPallets": [],
                },
            }
        customer_source = _customer_summary_frame()
        customer_counts = _customer_count_heatmap_data(
            params.year, params.month, customer_source
        )
        return {
            "ytdMonthlyTotal": _ytd_monthly_chart(params.year, params.month),
            "ytdBlHeatmap": _ytd_heatmap_chart(params.year, params.month, customer_counts),
            "customerBlHeatmap": _customer_bl_heatmap_chart(
                params.year, params.month, customer_source
            ),
            "ytdExecutedTable": _ytd_executed_table_payload(params.year, params.month),
            "quotesWonHistory": _quotes_won_chart(),
            "commercialYtdGrouped": _commercial_ytd_grouped_chart(params.year, params.month),
            "newCustomerYtdGrouped": _newcustomer_ytd_grouped_chart(params.year, params.month),
            "warehouseBilling": warehouse_billing,
        }

    return with_finance_cache(
        section="charts",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )


def build_finance_quotes_panel(params: FinanceFilterParams) -> dict[str, Any]:
    """Cards, WON history chart, and quotes-table row count. Used by Transport."""
    from api.app.services.finance.summary_service import _quotes_cards
    from api.app.services.finance.tables_service import _quotes_table_df

    refresh_token = get_finance_refresh_token()
    params_hash = filters_hash(
        section="quotes_panel",
        year=str(params.year),
        month=str(params.month),
    )

    def builder() -> dict[str, Any]:
        try:
            total_rows = len(_quotes_table_df(params))
        except Exception:
            total_rows = 0
        return {
            "quotesCards": _quotes_cards(params.year, params.month),
            "quotesWonHistory": _quotes_won_chart(),
            "quotesMeta": {"totalRows": total_rows},
        }

    return with_finance_cache(
        section="quotes_panel",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
        ttl=300,
    )
