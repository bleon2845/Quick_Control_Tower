"""Serie corta de billing. Solo meses reales: no rellena con ceros."""

from __future__ import annotations


def sparkline(values: list[float], *, limit: int = 6) -> list[float]:
    if limit < 1 or not values:
        return []
    return [float(value) for value in values[-limit:]]
