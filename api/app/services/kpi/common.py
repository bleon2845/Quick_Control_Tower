"""Shared KPI filter helpers for API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from services.app_auth_store import AppUser

DataSource = Literal["postgresql", "api"]


@dataclass
class KpiFilterParams:
    year: str = "All"
    month: str = "All"
    period: str = "All"
    client: str = "All"
    data_source: DataSource = "postgresql"


def enforce_client_for_user(requested: str, user: AppUser) -> str:
    if user.user_type == "client" and user.client_shortname:
        return user.client_shortname.strip().upper()
    return requested if requested != "All" else requested


def client_user_restricted_data_source(user: AppUser) -> bool:
    return user.user_type == "client"


def resolve_client_options(all_options: list[str], user: AppUser) -> list[str]:
    if user.user_type == "company":
        return all_options
    assigned = (user.client_shortname or "").strip().upper()
    return [assigned] if assigned else all_options
