"""Puerta pública del módulo warehouse."""

from __future__ import annotations

from typing import Mapping

from qct.modules.warehouse.application.dto import OpenAsnExtractResult
from qct.modules.warehouse.domain.issue_family import (
    classify_issue_family,
    family_order_count,
    normalize_order_number,
    order_key,
    share_of_orders,
)
from qct.modules.warehouse.domain.kpi_status import (
    ComplianceStatus,
    compliance_status,
    compliance_status_fields,
    late_status,
)
from qct.modules.warehouse.interface.jobs import run_open_asn_extract
from qct.modules.warehouse.wiring import load_open_asn_handler, open_asn_gateway

__all__ = [
    "ComplianceStatus",
    "classify_issue_family",
    "compliance_status",
    "family_order_count",
    "late_status",
    "load_open_asn_extract",
    "normalize_order_number",
    "order_key",
    "share_of_orders",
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
