"""Total de líneas y variación contra el periodo anterior."""

from __future__ import annotations

from typing import Sequence


def _finite(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def ratio(current: object, previous: object) -> float | None:
    """(actual − anterior) / abs(anterior). Anterior 0 o ausente: vacío."""
    left = _finite(current)
    right = _finite(previous)
    if left is None or right is None or right == 0:
        return None
    return (left - right) / abs(right)


def month_total(values: Sequence[object]) -> float:
    total = 0.0
    for value in values:
        number = _finite(value)
        if number is not None:
            total += number
    return total


def month_totals(series: Sequence[Sequence[object]]) -> list[float]:
    width = max((len(row) for row in series), default=0)
    return [month_total(row[index] if index < len(row) else None for row in series) for index in range(width)]


def period_variations(values: Sequence[object]) -> list[float | None]:
    previous: float | None = None
    variations: list[float | None] = []
    for value in values:
        current = _finite(value)
        variations.append(None if previous is None else ratio(current, previous))
        previous = current
    return variations
