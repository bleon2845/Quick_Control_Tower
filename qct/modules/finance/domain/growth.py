"""Estado de crecimiento y variación. El cero de crecimiento es neutro; el de variación, positivo."""

from __future__ import annotations

from typing import Literal, Mapping, Sequence

GrowthStatus = Literal["positive", "negative", "neutral"]
VariationStatus = Literal["positive", "negative"]


def _finite(value: object) -> float | None:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def month_growth_pct(current: float, previous: float) -> float | None:
    """MoM. Si el mes anterior es 0, el resultado es 0 solo cuando el actual también es 0."""
    if previous == 0:
        return 0.0 if current == 0 else None
    return (current - previous) / previous * 100.0


def growth_status(value: float | None) -> GrowthStatus | None:
    number = _finite(value)
    if number is None:
        return None
    if number > 0:
        return "positive"
    if number < 0:
        return "negative"
    return "neutral"


def variation_status(value: float | None) -> VariationStatus | None:
    """El cero permanece positivo. No usa la regla de crecimiento."""
    number = _finite(value)
    if number is None:
        return None
    if number < 0:
        return "negative"
    return "positive"


def growth_status_matrix(
    values: Sequence[Sequence[float | None]],
) -> list[list[GrowthStatus | None]]:
    return [[growth_status(cell) for cell in row] for row in values]


def _normalize_display_number(text: str) -> str:
    """El separador decimal es el que queda a la derecha cuando hay punto y coma."""
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            return text.replace(".", "").replace(",", ".")
        return text.replace(",", "")
    if "," in text:
        return text.replace(",", ".")
    return text


def parse_display_pct(value: object) -> float | None:
    number = _finite(value)
    if number is not None:
        return number
    if value is None:
        return None
    text = str(value).strip().replace(" ", "")
    if not text or text in {"—", "-", "–"}:
        return None
    text = text.rstrip("%").strip()
    if not text or text in {"—", "-", "–"}:
        return None
    text = _normalize_display_number(text).replace("+", "")
    try:
        parsed = float(text)
    except ValueError:
        return None
    if parsed != parsed:
        return None
    return parsed


def _growth_number(value: object, *, from_display: bool) -> float | None:
    number = _finite(value)
    if number is not None:
        return number
    if not from_display:
        return None
    return parse_display_pct(value)


def is_growth_column(column: str) -> bool:
    if column == "Avg Growth %":
        return True
    if "Δ%" in column:
        return True
    return "GROWTH" in column.upper()


def growth_status_rows(
    columns: Sequence[str],
    rows: Sequence[Mapping[str, object]],
    *,
    numeric_rows: Sequence[Mapping[str, object]] | None = None,
) -> list[dict[str, GrowthStatus | None]]:
    """Mapa hermano de cada fila. Con `numeric_rows`, el estado sale del número sin formatear."""
    growth_columns = [column for column in columns if is_growth_column(column)]
    source = numeric_rows if numeric_rows is not None else rows
    from_display = numeric_rows is None
    statuses: list[dict[str, GrowthStatus | None]] = []
    for index, _row in enumerate(rows):
        record = source[index] if index < len(source) else {}
        statuses.append(
            {
                column: growth_status(
                    _growth_number(record.get(column), from_display=from_display)
                )
                for column in growth_columns
            }
        )
    return statuses
