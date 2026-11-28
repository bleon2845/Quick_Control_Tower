"""Cumplimiento de deals creados. El equipo y el promedio del comercial son dos indicadores."""

from __future__ import annotations

from typing import Sequence

TEAM_TARGET = 80
REP_TARGET = 20


def _round_tenth(value: float) -> float:
    return round(value, 1)


def team_compliance_pct(total_deals: float, *, target: float | None) -> float | None:
    """Deals del equipo contra la meta del equipo. Sin meta, vacío."""
    if target is None or target <= 0:
        return None
    return _round_tenth(total_deals / target * 100.0)


def avg_rep_compliance_pct(owner_deals: Sequence[float], *, target: float | None) -> float | None:
    """Promedio de cada comercial contra su meta. El cero entra en el promedio."""
    if target is None or target <= 0 or not owner_deals:
        return None
    ratios = [deals / target * 100.0 for deals in owner_deals]
    return _round_tenth(sum(ratios) / len(ratios))


def team_compliance_series(
    totals: Sequence[float],
    *,
    target: float | None,
) -> list[float | None]:
    return [team_compliance_pct(total, target=target) for total in totals]


def avg_rep_compliance_series(
    owner_counts: Sequence[Sequence[float]],
    *,
    periods: int,
    target: float | None,
) -> list[float | None]:
    if periods <= 0:
        return []
    if target is None or target <= 0 or not owner_counts:
        return [None] * periods
    series: list[float | None] = []
    for index in range(periods):
        values = [float(row[index]) if index < len(row) else 0.0 for row in owner_counts]
        series.append(avg_rep_compliance_pct(values, target=target))
    return series
