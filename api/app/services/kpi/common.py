"""Shared KPI filter helpers for API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from services.app_auth_store import AppUser
from services.etl.sync_run_log import get_pipeline_last_sync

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


def with_kpi_last_sync(payload: dict[str, Any], pipeline: str) -> dict[str, Any]:
    """Attach a fresh ETL ``lastSync`` onto a KPI dashboard payload ``meta`` block."""
    meta = dict(payload.get("meta") or {})
    meta["lastSync"] = get_pipeline_last_sync(pipeline)
    return {**payload, "meta": meta}
