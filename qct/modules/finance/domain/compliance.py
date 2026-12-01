"""Cumplimiento de presupuesto. Una sola regla para tarjeta, tabla y heatmap."""

from __future__ import annotations

from typing import Literal, Mapping, Sequence

from qct.modules.finance.domain.growth import parse_display_pct

ComplianceStatus = Literal["positive", "warning", "negative"]
ComplianceRank = Literal["best", "worst"]


def is_compliance_column(column: str) -> bool:
    """Columna de cumplimiento contra presupuesto: el nombre trae COMPL y %."""
    return "COMPL" in column.upper() and "%" in column


def budget_compliance_status(value: object) -> ComplianceStatus | None:
    """>= 100 positivo, >= 90 aviso, por debajo negativo. Vacío no tiene estado.

    El número gana sobre el texto ya formateado.
    """
    number = parse_display_pct(value)
    if number is None:
        return None
    if number >= 100:
        return "positive"
    if number >= 90:
        return "warning"
    return "negative"


def compliance_ranks(
    labels: Sequence[str],
    values: Sequence[object],
) -> dict[str, ComplianceRank | None]:
    """Mejor y peor entre las líneas. No decide el color. Un solo valor o empate: null."""
    numbers = [parse_display_pct(value) for value in values]
    present = [number for number in numbers if number is not None]
    result: dict[str, ComplianceRank | None] = {label: None for label in labels}
    if len(present) < 2 or max(present) == min(present):
        return result
    best = max(present)
    worst = min(present)
    for label, number in zip(labels, numbers):
        if number is None:
            continue
        if number == best:
            result[label] = "best"
        elif number == worst:
            result[label] = "worst"
    return result


def compliance_status_rows(
    columns: Sequence[str],
    rows: Sequence[Mapping[str, object]],
    *,
    numeric_rows: Sequence[Mapping[str, object]] | None = None,
) -> list[dict[str, ComplianceStatus | None]]:
    """Mapa hermano de cada fila. Con `numeric_rows`, el estado sale del número sin formatear."""
    compliance_columns = [column for column in columns if is_compliance_column(column)]
    source = numeric_rows if numeric_rows is not None else rows
    statuses: list[dict[str, ComplianceStatus | None]] = []
    for index, _row in enumerate(rows):
        record = source[index] if index < len(source) else {}
        statuses.append(
            {column: budget_compliance_status(record.get(column)) for column in compliance_columns}
        )
    return statuses


def compliance_status_matrix(
    values: Sequence[Sequence[object]],
) -> list[list[ComplianceStatus | None]]:
    """Misma regla, celda por celda, para el heatmap YTD."""
    return [[budget_compliance_status(cell) for cell in row] for row in values]
