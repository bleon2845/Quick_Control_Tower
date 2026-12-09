"""Constantes del snapshot ``staging.quickapp_quote`` (ETL BI Smart quotations)."""

from __future__ import annotations

import unicodedata

from sqlalchemy.engine import Engine

from qct.modules.transport.infrastructure.schema_requirements import (
    QUICKAPP_QUOTES,
    require_transport_relations,
)
from services.database import engine
from services.finance_bl_lines import BL_DRAYAGE

FLORIDA_LOCAL_INLAND_FREIGHT = "FLORIDA LOCAL INLAND FREIGHT"
INTERSTATE_INLAND_FREIGHT = "INTERSTATE INLAND FREIGHT"
INTERSTATE_DRAYAGE_SERVICE_TYPE = "DRAYAGE."
BL_DISTRIBUTION = "DISTRIBUTION"
BL_LOCAL = "LOCAL"


def _normalize_key(value: str | None) -> str:
    text_val = str(value or "").strip().upper()
    text_val = (
        unicodedata.normalize("NFKD", text_val)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return " ".join(text_val.split()).rstrip(".")


def resolve_quickapp_quote_bl(service_line: str | None, service_type: str | None) -> str | None:
    """
    Deriva BL a partir de ``service_line`` y ``service_type``.

    - INTERSTATE INLAND FREIGHT + DRAYAGE. → DRAYAGE
    - FLORIDA LOCAL INLAND FREIGHT + DISTRIBUTION → DISTRIBUTION
    - FLORIDA LOCAL INLAND FREIGHT + cualquier otro service_type → LOCAL
    """
    line = _normalize_key(service_line)
    tipo = _normalize_key(service_type)

    if line == _normalize_key(INTERSTATE_INLAND_FREIGHT):
        if tipo == "DRAYAGE":
            return BL_DRAYAGE
        return None

    if line == _normalize_key(FLORIDA_LOCAL_INLAND_FREIGHT):
        if tipo == "DISTRIBUTION":
            return BL_DISTRIBUTION
        return BL_LOCAL

    return None


def ensure_quickapp_quotes_schema(eng: Engine | None = None) -> None:
    """Exige ``staging.quickapp_quote`` (sin DDL). Script 047/122 ya aplicados."""
    require_transport_relations(eng or engine, QUICKAPP_QUOTES)


def quickapp_quotes_source_where_sql(*, year: int, month: int) -> str:
    return (
        f"("
        f"s.service_line = '{FLORIDA_LOCAL_INLAND_FREIGHT}' "
        f"OR ("
        f"s.service_line = '{INTERSTATE_INLAND_FREIGHT}' "
        f"AND s.service_type = '{INTERSTATE_DRAYAGE_SERVICE_TYPE}'"
        f")"
        f") "
        f"AND s.quote_date >= make_date({int(year)}, {int(month)}, 1) "
        f"AND s.quote_date < make_date({int(year)}, {int(month)}, 1) + INTERVAL '1 month'"
    )
