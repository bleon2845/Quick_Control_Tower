"""Shared quote-line classification and the Quotes-tab sync timestamps.

The Primus + QuickApp cards and unified quote report were removed from the
Transport Quotes tab. Summary, Services, and the dashboard still classify
those source rows with the helpers below.
"""

from __future__ import annotations

import unicodedata
from typing import Any

from sqlalchemy import text

from services.database import engine
from services.finance_bl_lines import BL_DEDICATED, BL_DRAYAGE, BL_TRANSFER

_TRANSFER_TIPOS = frozenset({"AIRPORT TRANSFER", "FTL", "LTL"})
_DEDICATED_TIPOS = frozenset({"DEDICATED", "DISTRIBUTION"})
_FLORIDA_LOCAL = "FLORIDA LOCAL INLAND FREIGHT"
_INTERSTATE = "INTERSTATE INLAND FREIGHT"


def _normalize_key(value: str | None) -> str:
    text_val = str(value or "").strip().upper()
    text_val = (
        unicodedata.normalize("NFKD", text_val)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return " ".join(text_val.split()).rstrip(".")


def classify_primus_quote_line(vendor_name: str | None) -> str:
    """Primus Cost Quote line. Vendor ``FTL`` maps to FTL; every other vendor is LTL."""
    if _normalize_key(vendor_name) == "FTL":
        return "FTL"
    return "LTL"


def resolve_quickapp_quote_service_line(
    service_line: str | None,
    service_type: str | None,
    bl: str | None = None,
) -> str | None:
    """Map a QuickApp quotation to Dedicated, Transfer, or Drayage."""
    line = _normalize_key(service_line)
    tipo = _normalize_key(service_type)
    stored = _normalize_key(bl)

    if stored == BL_DRAYAGE or (line == _normalize_key(_INTERSTATE) and tipo == "DRAYAGE"):
        return BL_DRAYAGE

    if line == _normalize_key(_FLORIDA_LOCAL) or stored in {
        "LOCAL",
        "DISTRIBUTION",
        BL_TRANSFER,
        BL_DEDICATED,
    }:
        if tipo in _DEDICATED_TIPOS or stored in {"DISTRIBUTION", BL_DEDICATED}:
            return BL_DEDICATED
        if tipo in _TRANSFER_TIPOS or stored in {"LOCAL", BL_TRANSFER}:
            return BL_TRANSFER
        if stored == BL_DEDICATED:
            return BL_DEDICATED
        if stored == BL_TRANSFER:
            return BL_TRANSFER

    return None


def _iso_ts(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


_LAST_SYNC_SQL = text(
    """
    SELECT
        (SELECT MAX(synced_at) FROM staging.primus_quote) AS primus_synced_at,
        (SELECT MAX(synced_at) FROM staging.quickapp_quote) AS quickapp_synced_at
    """
)


def build_quotes_last_sync() -> dict[str, str | None]:
    with engine.connect() as conn:
        row = conn.execute(_LAST_SYNC_SQL).mappings().one()
    return {
        "primus": _iso_ts(row["primus_synced_at"]),
        "quickApp": _iso_ts(row["quickapp_synced_at"]),
    }
