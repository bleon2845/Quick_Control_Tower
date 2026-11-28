"""Participación con un decimal."""

from __future__ import annotations


def share_pct(part: object, total: object) -> float | None:
    try:
        numerator = float(part)  # type: ignore[arg-type]
        denominator = float(total)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if isinstance(part, bool) or isinstance(total, bool):
        return None
    if numerator != numerator or denominator != denominator or denominator <= 0:
        return None
    return round((numerator / denominator) * 100, 1)
