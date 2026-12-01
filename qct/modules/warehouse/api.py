"""Puerta pública del módulo warehouse."""

from __future__ import annotations

from typing import Mapping

from qct.modules.warehouse.application.dto import OpenAsnExtractResult
from qct.modules.warehouse.domain.hourly_board import (
    board_totals,
    combined_delta,
    merge_status_deltas,
    must_ship_not_started_flag,
    peak_hour,
    series_peaks,
)
from qct.modules.warehouse.domain.issue_family import (
    classify_issue_family,
    family_order_count,
    normalize_order_number,
    order_key,
    share_of_orders,
)
from qct.modules.warehouse.domain.in_full_monthly import (
    filtered_issue_orders,
    in_full_counts,
    monthly_in_full,
)
from qct.modules.warehouse.domain.kpi_status import (
    ComplianceStatus,
    compliance_status,
    compliance_status_fields,
    late_status,
    quantity_received_status,
)
from qct.modules.warehouse.domain.storage_occupancy import (
    catalog_rack_count,
    dominant_client,
    is_multi_sku,
    multi_sku_count,
    occupancy_pct,
    rack_match,
    rank_clients,
    warehouse_occupancy,
)
from qct.modules.warehouse.interface.jobs import run_open_asn_extract
from qct.modules.warehouse.wiring import load_open_asn_handler, open_asn_gateway

# Storage, el tablero horario y el correo no guardan el JSON en caché.
# Una caché de respuesta futura debe incluir esta versión.
WAREHOUSE_PAYLOAD_VERSION = "rack-board-1"

__all__ = [
    "WAREHOUSE_PAYLOAD_VERSION",
    "ComplianceStatus",
    "board_totals",
    "catalog_rack_count",
    "classify_issue_family",
    "combined_delta",
    "compliance_status",
    "dominant_client",
    "family_order_count",
    "filtered_issue_orders",
    "in_full_counts",
    "monthly_in_full",
    "is_multi_sku",
    "late_status",
    "load_open_asn_extract",
    "merge_status_deltas",
    "multi_sku_count",
    "must_ship_not_started_flag",
    "normalize_order_number",
    "occupancy_pct",
    "order_key",
    "peak_hour",
    "quantity_received_status",
    "rack_match",
    "rank_clients",
    "series_peaks",
    "share_of_orders",
    "warehouse_occupancy",
    "with_compliance_statuses",
]


def with_compliance_statuses(summary: Mapping[str, object]) -> dict[str, object]:
    """Agrega los estados. Los porcentajes que ya viajan se quedan."""
    payload = dict(summary)
    payload.update(compliance_status_fields(payload))
    return payload


def load_open_asn_extract() -> OpenAsnExtractResult:
    """Extrae los ASN abiertos y los guarda. La HTTP queda fuera de la transacción."""
    return run_open_asn_extract(open_asn_gateway(), load_open_asn_handler())
