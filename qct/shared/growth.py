"""Columnas de crecimiento. Finanzas y Transporte usan la misma detección."""

from __future__ import annotations


def is_growth_column(column: str) -> bool:
    if column == "Avg Growth %":
        return True
    if "Δ%" in column:
        return True
    return "GROWTH" in column.upper()
