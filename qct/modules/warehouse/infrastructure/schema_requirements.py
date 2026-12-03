"""Relaciones que Warehouse exige en runtime (sin DDL). Capas ASN/Orders/Overview/KPI/Storage."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import require_relations

MINTSOFT_CLIENT: tuple[str, ...] = ("public.mintsoft_client",)

MINTSOFT_ASN: tuple[str, ...] = (
    "raw.mintsoft_asn",
    "staging.mintsoft_asn_line",
    "analytics.asn_line",
    "analytics.inbound_monthly_kpi_archive",
    "analytics.inbound_monthly_kpi_recent",
    "analytics.inbound_monthly_ontime_archive",
    "analytics.inbound_monthly_ontime_recent",
)

MINTSOFT_ORDERS: tuple[str, ...] = (
    "raw.mintsoft_order",
    "staging.mintsoft_order_line",
    "staging.mintsoft_order_namevalue",
    "analytics.order_line",
    "analytics.outbound_monthly_kpi_archive",
    "analytics.outbound_monthly_kpi_recent",
    "analytics.outbound_monthly_ontime_archive",
    "analytics.outbound_monthly_ontime_recent",
    "warehouse.outbound_ontime_override",
)

MINTSOFT_ORDERS_NEW: tuple[str, ...] = ("analytics.overview_order_line",)

MINTSOFT_ORDERS_DOWNLOAD_VALIDATION: tuple[str, ...] = (
    "public.mintsoft_orders_download_validation",
)

MINTSOFT_ASN_DOWNLOAD_VALIDATION: tuple[str, ...] = (
    "public.mintsoft_asn_download_validation",
)

MINTSOFT_ORDERS_ANALYTICS: tuple[str, ...] = ("analytics.order_line",)

OPERATIONAL_OVERVIEW_SNAPSHOT: tuple[str, ...] = (
    "analytics.overview_snapshot_run",
    "analytics.overview_snapshot_section",
    "analytics.overview_snapshot_order",
    "analytics.overview_snapshot_status",
)

WAREHOUSE_LOCATION: tuple[str, ...] = (
    "raw.mintsoft_location",
    "warehouse.location",
)

WAREHOUSE_STORAGE_SNAPSHOT: tuple[str, ...] = (
    "analytics.storage_location_snapshot",
)

KPI_IN_FULL: tuple[str, ...] = (
    "warehouse.in_full_issue",
    "warehouse.in_full_order",
)

KPI_ON_TIME: tuple[str, ...] = ("warehouse.on_time_issue",)

ALL_WAREHOUSE_REQUIREMENT_GROUPS: tuple[tuple[str, ...], ...] = (
    MINTSOFT_CLIENT,
    MINTSOFT_ASN,
    MINTSOFT_ORDERS,
    MINTSOFT_ORDERS_NEW,
    MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
    MINTSOFT_ASN_DOWNLOAD_VALIDATION,
    MINTSOFT_ORDERS_ANALYTICS,
    OPERATIONAL_OVERVIEW_SNAPSHOT,
    WAREHOUSE_LOCATION,
    WAREHOUSE_STORAGE_SNAPSHOT,
    KPI_IN_FULL,
    KPI_ON_TIME,
)


def require_warehouse_relations(engine: Engine, relations: Sequence[str]) -> None:
    """Atajo tipado: delega en ``qct.core.db.schema_guard.require_relations``."""
    require_relations(engine, relations)
