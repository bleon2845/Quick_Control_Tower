"""Shared commercial filter params for API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

FreqCode = Literal["D", "W", "M", "Y"]


@dataclass
class BlockFilterParams:
    year: str = "Todos"
    month: str = "Todos"
    day: str = "Todos"
    freq: FreqCode = "M"
    """Win probability % filter; only applied for open-block queries (``Todos`` = all)."""
    probability: str = "Todos"

    def cache_key(self) -> str:
        return f"{self.year}|{self.month}|{self.day}|{self.freq}|{self.probability}"


@dataclass
class CommercialFilterParams:
    open_block: BlockFilterParams
    closed_block: BlockFilterParams
    """Grain solo para chart Deals by Win Probability (D/W/M)."""
    prospecting_freq: Literal["D", "W", "M"] = "D"

    def filters_hash(self) -> str:
        return (
            f"open={self.open_block.cache_key()};closed={self.closed_block.cache_key()};"
            f"prospectingFreq={self.prospecting_freq}"
        )
