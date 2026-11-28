"""Probabilidad siempre en 0–100. La escala se decide una vez por columna."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, Sequence

ProbabilityStatus = Literal["high", "mid", "low"]


def _finite(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        value = text
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def normalize_probability_column(values: Sequence[object]) -> list[float | None]:
    """Si el máximo de la columna es ≤ 1.0001, multiplica toda la columna por 100."""
    numbers = [_finite(value) for value in values]
    finite = [number for number in numbers if number is not None]
    if not finite:
        return numbers
    scale = 100.0 if 0 <= max(finite) <= 1.0001 else 1.0
    return [None if number is None else number * scale for number in numbers]


def _half_up(value: float) -> int:
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def probability_status(value: object) -> ProbabilityStatus | None:
    """Banda de un valor que ya está en la escala de su columna."""
    percent = _finite(value)
    if percent is None:
        return None
    rounded = _half_up(percent)
    if rounded >= 90:
        return "high"
    if rounded >= 75:
        return "mid"
    if rounded >= 50:
        return "low"
    return None


def probability_status_column(values: Sequence[object]) -> list[ProbabilityStatus | None]:
    return [probability_status(value) for value in normalize_probability_column(values)]
