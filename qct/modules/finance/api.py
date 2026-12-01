"""Puerta pública de las reglas de finanzas."""

from __future__ import annotations

from datetime import date

from qct.modules.finance.application.dto import GrowthStatus, VariationStatus
from qct.modules.finance.domain.compliance import (
    budget_compliance_status,
    compliance_ranks,
    compliance_status_matrix,
    compliance_status_rows,
)
from qct.modules.finance.domain.alerts import alert_count
from qct.modules.finance.domain.billing_series import sparkline
from qct.modules.finance.domain.customer_heatmap import column_totals, total_growth
from qct.modules.finance.domain.growth import (
    growth_status,
    growth_status_matrix,
    growth_status_rows,
    is_growth_column,
    month_growth_pct,
    variation_status,
)
from qct.modules.finance.domain.tariff import month_concept_costs
from qct.modules.finance.domain.trend import closed_month_trend

__all__ = [
    "GrowthStatus",
    "VariationStatus",
    "alert_count",
    "budget_compliance_status",
    "compliance_ranks",
    "compliance_status_matrix",
    "compliance_status_rows",
    "closed_month_trend",
    "column_totals",
    "growth_status",
    "growth_status_matrix",
    "growth_status_rows",
    "is_growth_column",
    "month_growth_pct",
    "month_tariff_card",
    "quotes_won_history_payload",
    "sparkline",
    "total_growth",
    "trend_for_periods",
    "variation_status",
    "warehouse_series_fields",
]


def month_tariff_card(week_cards: list[list[dict]], *, label: str) -> dict:
    return {"label": label, "lines": month_concept_costs(week_cards)}


def warehouse_series_fields(
    *,
    receiving_change_pct: float | None,
    storage_change_pct: float | None,
    outbound_change_pct: float | None,
    receiving_trend: list[float],
    storage_trend: list[float],
    outbound_trend: list[float],
) -> dict[str, object]:
    return {
        "receivingChangeStatus": variation_status(receiving_change_pct),
        "storageChangeStatus": variation_status(storage_change_pct),
        "outboundChangeStatus": variation_status(outbound_change_pct),
        "receivingSparkline": sparkline(receiving_trend),
        "storageSparkline": sparkline(storage_trend),
        "outboundSparkline": sparkline(outbound_trend),
    }


def quotes_won_history_payload(
    periods: list[str],
    quote_count: list[int],
    invoice_value: list[float],
    period_months: list[tuple[int, int]],
    *,
    today: date,
) -> dict[str, object]:
    return {
        "periods": periods,
        "quoteCount": quote_count,
        "invoiceValue": invoice_value,
        "trend": closed_month_trend([float(value) for value in quote_count], period_months, today=today),
    }


def trend_for_periods(
    values: list[float],
    periods: list[tuple[int, int]],
    *,
    today: date,
) -> list[float | None]:
    return closed_month_trend(values, periods, today=today)
