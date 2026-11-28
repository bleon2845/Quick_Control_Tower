"""Puerta pública de los cálculos de transporte."""

from __future__ import annotations

from datetime import date
from typing import Mapping, Sequence

from qct.modules.transport.domain.mode_total import mode_revenue
from qct.modules.transport.domain.ratio import month_total, month_totals, period_variations, ratio
from qct.modules.transport.domain.variation import growth_status_rows, variation_status
from qct.shared.trend import closed_month_trend

TRANSPORT_PAYLOAD_VERSION = "trend-funnel-1"

__all__ = [
    "TRANSPORT_PAYLOAD_VERSION",
    "growth_status_rows",
    "mode_revenue",
    "month_over_month_extras",
    "month_total",
    "month_totals",
    "monthly_trend",
    "period_variations",
    "ratio",
    "status_map",
    "variation_status",
]


def monthly_trend(
    values: Sequence[float],
    periods: Sequence[tuple[int, int]],
    *,
    today: date,
) -> list[float | None]:
    return closed_month_trend(list(values), list(periods), today=today)


def status_map(values: Mapping[str, object]) -> dict[str, str | None]:
    return {key: variation_status(value) for key, value in values.items()}


def month_over_month_extras(
    lines: Mapping[str, Mapping[str, Sequence[object]]],
) -> dict[str, object]:
    metrics = ("revenue", "services", "gp")
    totals: dict[str, list[float]] = {}
    variations: dict[str, list[float | None]] = {}
    statuses: dict[str, list[str | None]] = {}
    for metric in metrics:
        series = [row.get(metric, []) for row in lines.values()]
        totals[metric] = month_totals(series)
        variations[metric] = period_variations(totals[metric])
        statuses[metric] = [variation_status(value) for value in variations[metric]]
    line_variations: dict[str, dict[str, list[float | None]]] = {}
    line_statuses: dict[str, dict[str, list[str | None]]] = {}
    for name, row in lines.items():
        line_variations[name] = {}
        line_statuses[name] = {}
        for metric in metrics:
            metric_variations = period_variations(row.get(metric, []))
            line_variations[name][metric] = metric_variations
            line_statuses[name][metric] = [variation_status(value) for value in metric_variations]
    return {
        "totals": totals,
        "variations": variations,
        "variationStatus": statuses,
        "lineVariations": line_variations,
        "lineVariationStatus": line_statuses,
    }
