"""Fila Total del heatmap de clientes. El MoM es el de la suma, no la suma de los MoM."""

from __future__ import annotations

from qct.modules.finance.domain.growth import month_growth_pct


def column_totals(counts: list[list[int]]) -> list[int]:
    if not counts:
        return []
    width = len(counts[0])
    return [int(sum(row[index] for row in counts)) for index in range(width)]


def total_growth(totals: list[int]) -> list[float | None]:
    growth: list[float | None] = []
    previous: int | None = None
    for value in totals:
        if previous is None:
            growth.append(None)
        else:
            growth.append(month_growth_pct(float(value), float(previous)))
        previous = value
    return growth
