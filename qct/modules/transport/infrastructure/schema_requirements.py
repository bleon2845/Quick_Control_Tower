"""Relaciones que Transport exige en runtime (sin DDL). Capas Primus/QuickApp."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import require_relations

PRIMUS_API_EXTRACT: tuple[str, ...] = ("raw.primus_api_extract",)

PRIMUS_SHIPMENTS: tuple[str, ...] = ("staging.primus_shipment",)

PRIMUS_QUOTES: tuple[str, ...] = ("staging.primus_quote",)

QUICKAPP_QUOTES: tuple[str, ...] = ("staging.quickapp_quote",)

PRIMUS_SHIPMENTS_ANALYTICS: tuple[str, ...] = (
    "analytics.shipment",
    "transport.sync_meta",
)

PRIMUS_OPEN_CLOSED: tuple[str, ...] = (
    "analytics.shipment_open",
    "analytics.shipment_closed",
)

# Equivalente a lo que antes creaba ensure_primus_api_schema (062–069, 074 + 073 meta).
PRIMUS_API: tuple[str, ...] = (
    *PRIMUS_QUOTES,
    *PRIMUS_SHIPMENTS,
    *PRIMUS_SHIPMENTS_ANALYTICS,
    *PRIMUS_API_EXTRACT,
    *PRIMUS_OPEN_CLOSED,
)

ALL_TRANSPORT_REQUIREMENT_GROUPS: tuple[tuple[str, ...], ...] = (
    PRIMUS_API_EXTRACT,
    PRIMUS_SHIPMENTS,
    PRIMUS_QUOTES,
    QUICKAPP_QUOTES,
    PRIMUS_SHIPMENTS_ANALYTICS,
    PRIMUS_OPEN_CLOSED,
)


def require_transport_relations(engine: Engine, relations: Sequence[str]) -> None:
    """Atajo tipado: delega en ``qct.core.db.schema_guard.require_relations``."""
    require_relations(engine, relations)
