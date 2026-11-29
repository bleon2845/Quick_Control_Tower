"""Total del gráfico de pipeline. Solo el total oficial, que ya incluye lo perdido."""

from __future__ import annotations


def pipeline_chart_total(total_amount: object) -> float | None:
    """El gráfico usa `totalAmount` (abierto + ganado + perdido). Si falta, queda vacío."""
    if isinstance(total_amount, bool) or total_amount is None:
        return None
    try:
        number = float(total_amount)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number
