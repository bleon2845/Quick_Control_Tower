"""Relaciones que Warehouse exige en runtime (sin DDL). Paso B2 ronda 1."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import require_relations

MINTSOFT_CLIENT: tuple[str, ...] = ("public.mintsoft_client",)

MINTSOFT_ASN: tuple[str, ...] = (
    "public.mintsoft_asn_list",
    "public.mintsoft_asn_analytics",
    "public.inbound_monthly_kpi_archive",
    "public.inbound_monthly_kpi_recent",
    "public.inbound_monthly_ontime_archive",
    "public.inbound_monthly_ontime_recent",
)

MINTSOFT_ORDERS: tuple[str, ...] = (
    "public.mintsoft_orders_list",
    "public.mintsoft_orders_namevalues_list",
    "public.mintsoft_orders_analytics",
    "public.outbound_monthly_kpi_archive",
    "public.outbound_monthly_kpi_recent",
    "public.outbound_monthly_ontime_archive",
    "public.outbound_monthly_ontime_recent",
)

MINTSOFT_ORDERS_NEW: tuple[str, ...] = ("public.mintsoft_orders_new",)

MINTSOFT_ORDERS_DOWNLOAD_VALIDATION: tuple[str, ...] = (
    "public.mintsoft_orders_download_validation",
)

MINTSOFT_ASN_DOWNLOAD_VALIDATION: tuple[str, ...] = (
    "public.mintsoft_asn_download_validation",
)

MINTSOFT_ORDERS_ANALYTICS: tuple[str, ...] = ("public.mintsoft_orders_analytics",)

OPERATIONAL_OVERVIEW_SNAPSHOT: tuple[str, ...] = (
    "public.operational_overview_snapshot_run",
    "public.operational_overview_snapshot_section",
    "public.operational_overview_snapshot_order",
    "public.operational_overview_snapshot_status",
)

WAREHOUSE_LOCATION: tuple[str, ...] = ("public.warehouse_location",)

KPI_IN_FULL: tuple[str, ...] = (
    "public.kpi_in_full_novedad",
    "public.kpi_in_full_order",
)

KPI_ON_TIME: tuple[str, ...] = ("public.kpi_on_time_novedad",)

# Todas las listas usadas por el código Warehouse de esta ronda (pruebas).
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
    KPI_IN_FULL,
    KPI_ON_TIME,
)


def require_warehouse_relations(engine: Engine, relations: Sequence[str]) -> None:
    """Atajo tipado: delega en ``qct.core.db.schema_guard.require_relations``."""
    require_relations(engine, relations)
