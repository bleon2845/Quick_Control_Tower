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
    warehouse_client: str = "All"

    def table_filters_hash(self) -> str:
        return (
            f"{self.year}|{self.month}|{self.business_line}|{self.bdm}|"
            f"{self.customer}|{self.warehouse_client}"
        )
