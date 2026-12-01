"""GP y participación del panel de transporte.

La escala es 0 a 1, la misma que ya manda el panel:
`share` es ingreso de la línea / ingreso del periodo y `gpPct` es GP / ingreso.
"""

from __future__ import annotations

from typing import Literal

ShareStatus = Literal["positive", "neutral", "negative"]
GpStatus = Literal["positive", "negative"]

# Valores de hoy. wiring.py puede sustituirlos con el entorno.
DEFAULT_GP_HEALTHY = 0.15
DEFAULT_SHARE_POSITIVE = 0.25
DEFAULT_SHARE_NEUTRAL = 0.10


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


def share_status(
    value: object,
    *,
    positive_from: float = DEFAULT_SHARE_POSITIVE,
    neutral_from: float = DEFAULT_SHARE_NEUTRAL,
) -> ShareStatus | None:
    """Positive desde 25 %, neutral desde 10 %, negative por debajo. Vacío sin estado."""
    number = _finite(value)
    if number is None:
        return None
    if number >= positive_from:
        return "positive"
    if number >= neutral_from:
        return "neutral"
    return "negative"


def gp_status(
    value: object,
    *,
    has_cost: bool,
    healthy_from: float = DEFAULT_GP_HEALTHY,
) -> GpStatus | None:
    """GP sano desde 15 %. Sin costo, o sin porcentaje, no hay estado."""
    if not has_cost:
        return None
    number = _finite(value)
    if number is None:
        return None
    if number >= healthy_from:
        return "positive"
    return "negative"
