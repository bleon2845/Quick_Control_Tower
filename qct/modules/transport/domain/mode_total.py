"""Suma del USD de las líneas de un modo. ALL suma todas."""

from __future__ import annotations

from typing import Mapping, Sequence

from qct.modules.transport.domain.ratio import month_total


def mode_revenue(
    usd_by_line: Mapping[str, Sequence[object]],
    mode: str | None = "ALL",
) -> list[float]:
    if not usd_by_line:
        return []
    wanted = str(mode or "ALL").strip().upper()
    chosen = (
        list(usd_by_line)
        if wanted == "ALL"
        else [key for key in usd_by_line if key.upper() == wanted]
    )
    width = max(len(series) for series in usd_by_line.values())
    return [
        month_total(usd_by_line[key][index] if index < len(usd_by_line[key]) else None for key in chosen)
        for index in range(width)
    ]
