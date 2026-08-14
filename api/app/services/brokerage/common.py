"""Shared filter params for Brokerage dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ModeCode = Literal["ALL", "LTL", "FTL"]


@dataclass(frozen=True)
class BrokerageFilterParams:
    mode: ModeCode = "ALL"
    comercial: str = "ALL"
    client: str = "ALL"
    transit_status: str = "ALL"
