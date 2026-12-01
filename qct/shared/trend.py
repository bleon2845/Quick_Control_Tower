"""Recta de mínimos cuadrados. El mes calendario en curso no entra en la pendiente."""

from __future__ import annotations

from datetime import date


def closed_month_trend(
    values: list[float],
    periods: list[tuple[int, int]],
    *,
    today: date,
) -> list[float | None]:
    """Ajusta la recta sin el mes de `today` y la evalúa en todos los puntos, incluido ese mes."""
    if len(values) != len(periods):
        raise ValueError("values and periods must have the same length")
    exclude = [
        int(year) == today.year and int(month) == today.month
        for year, month in periods
    ]
    return project_trend([float(value) for value in values], exclude)


def project_trend(values: list[float], exclude: list[bool] | None = None) -> list[float | None]:
    """Proyecta la recta sobre todos los índices. Hacen falta dos puntos cerrados."""
    count = len(values)
    if count == 0:
        return []
    skipped = exclude if exclude is not None else [False] * count
    if len(skipped) != count:
        raise ValueError("exclude must match values")
    fit_index = [index for index, skip in enumerate(skipped) if not skip]
    if len(fit_index) < 2:
        return [None] * count
    mean_x = sum(fit_index) / len(fit_index)
    mean_y = sum(values[index] for index in fit_index) / len(fit_index)
    denom = sum((index - mean_x) ** 2 for index in fit_index)
    if denom == 0:
        return [mean_y] * count
    slope = (
        sum((index - mean_x) * (values[index] - mean_y) for index in fit_index) / denom
    )
    intercept = mean_y - slope * mean_x
    return [slope * index + intercept for index in range(count)]
