"""Estado de una variación según el signo, y el mapa de la grilla."""

from __future__ import annotations

from typing import Literal, Mapping, Sequence

from qct.shared.growth import is_growth_column

VariationStatus = Literal["positive", "negative", "neutral"]


def variation_status(value: object) -> VariationStatus | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    if number > 0:
        return "positive"
    if number < 0:
        return "negative"
    return "neutral"


def growth_status_rows(
    columns: Sequence[str],
    rows: Sequence[Mapping[str, object]],
    *,
    numeric_rows: Sequence[Mapping[str, object]] | None = None,
) -> list[dict[str, VariationStatus | None]]:
    """Mapa hermano de cada fila. Con `numeric_rows`, el estado sale del número sin formatear."""
    growth_columns = [column for column in columns if is_growth_column(column)]
    source = numeric_rows if numeric_rows is not None else rows
    statuses: list[dict[str, VariationStatus | None]] = []
    for index, _row in enumerate(rows):
        record = source[index] if index < len(source) else {}
        statuses.append({column: variation_status(record.get(column)) for column in growth_columns})
    return statuses
