"""Comprueba las relaciones de billing de Warehouse. No crea ni altera nada.

Antes este módulo volvía a ejecutar 085–088 y ajustaba la PK de
``warehouse_storage_location`` en cada llamada. Esos scripts y el 119 ya están
aplicados en producción, y el 086 hace ``ALTER TABLE mintsoft_asn_analytics``,
que desde el script 126 es una vista: el DDL fallaba. Ahora solo se verifica
que los objetos existan (``scripts/migrate.py --apply`` los crea).
"""

from __future__ import annotations

from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import require_relations
from services.database import engine

WAREHOUSE_BILLING_RELATIONS: tuple[str, ...] = (
    "public.warehouse_tariff",
    "analytics.storage_location_snapshot",
    "analytics.asn_line",
)


def ensure_warehouse_billing_schema(eng: Engine | None = None) -> None:
    """Exige que existan las tablas de billing de Warehouse (sin DDL)."""
    require_relations(eng or engine, WAREHOUSE_BILLING_RELATIONS)
