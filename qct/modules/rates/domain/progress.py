"""Porcentaje de avance de una corrida. Sin IO."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def progress_percent(done: int, total: int) -> int:
    """min(100, redondeo de hechos / total × 100). Si el total es 0, el resultado es 0.

    El redondeo es mitad hacia arriba, como el entero que ya mostraba la pantalla.
    """
    if total <= 0:
        return 0
    raw = (Decimal(done) / Decimal(total) * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return min(100, int(raw))
