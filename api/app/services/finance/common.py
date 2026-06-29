"""Shared finance filter params for API."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FinanceFilterParams:
    year: int
    month: int
    business_line: str = "All"
    bdm: str = "All"
    customer: str = "All"

    def table_filters_hash(self) -> str:
        return f"{self.year}|{self.month}|{self.business_line}|{self.bdm}|{self.customer}"
