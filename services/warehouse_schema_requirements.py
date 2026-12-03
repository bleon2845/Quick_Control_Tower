"""Re-export temporal. Preferir ``qct.modules.warehouse.infrastructure.schema_requirements``."""

from __future__ import annotations

from qct.modules.warehouse.infrastructure.schema_requirements import (  # noqa: F401
    ALL_WAREHOUSE_REQUIREMENT_GROUPS,
    KPI_IN_FULL,
    KPI_ON_TIME,
    MINTSOFT_ASN,
    MINTSOFT_ASN_DOWNLOAD_VALIDATION,
    MINTSOFT_CLIENT,
    MINTSOFT_ORDERS,
    MINTSOFT_ORDERS_ANALYTICS,
    MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
    MINTSOFT_ORDERS_NEW,
    OPERATIONAL_OVERVIEW_SNAPSHOT,
    WAREHOUSE_LOCATION,
    WAREHOUSE_STORAGE_SNAPSHOT,
    require_warehouse_relations,
)
