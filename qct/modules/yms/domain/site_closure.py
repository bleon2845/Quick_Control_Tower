"""Cierres de sitio (festivos y manuales)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from qct.modules.yms.domain.errors import SiteClosed


@dataclass(frozen=True, slots=True)
class SiteClosure:
    closed_on: date
    reason: str


def ensure_site_open(day: date, closures: Sequence[SiteClosure]) -> None:
    """Lanza SiteClosed si el día local está en la lista de cierres."""
    for closure in closures:
        if closure.closed_on == day:
            raise SiteClosed(
                f"Site closed on {day.isoformat()}: {closure.reason}"
            )
