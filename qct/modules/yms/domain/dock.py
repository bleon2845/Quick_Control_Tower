"""Muelle y dirección de servicio."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Direction(str, Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class DockDirection(str, Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    BOTH = "both"


class DockKind(str, Enum):
    DOCK = "dock"
    RAMP = "ramp"


@dataclass(frozen=True, slots=True)
class Dock:
    id: int
    site_id: int
    code: str
    name: str
    direction: DockDirection
    is_active: bool = True
    out_of_service_note: str | None = None
    kind: DockKind = DockKind.DOCK

    def can_serve(self, operation: Direction) -> bool:
        if not self.is_active:
            return False
        if self.direction is DockDirection.BOTH:
            return True
        return self.direction.value == operation.value
