"""Porcentajes de deals ganados. El estado sale del conteo, antes de formatear."""

from __future__ import annotations

from typing import Sequence


def won_pct(numerator: float, denominator: float) -> float:
    """Ganados / creados, un decimal. Sin creados, 0."""
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator * 100.0, 1)


def won_pct_series(
    numerators: Sequence[float],
    denominators: Sequence[float],
) -> list[float]:
    length = max(len(numerators), len(denominators))
    return [
        won_pct(
            float(numerators[index]) if index < len(numerators) else 0.0,
            float(denominators[index]) if index < len(denominators) else 0.0,
        )
        for index in range(length)
    ]


def annual_won_pct(closed: Sequence[float], created: Sequence[float]) -> float:
    """Suma del año. No se repite en cada mes de la serie."""
    return won_pct(float(sum(closed)), float(sum(created)))


deals_won_pct = won_pct
