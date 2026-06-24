"""Esquema y constantes del snapshot ``quickapp_quotes`` (ETL BI Smart quotations)."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

_TABLE = "quickapp_quotes"
_DDL = "047_quickapp_quotes.sql"

FLORIDA_LOCAL_INLAND_FREIGHT = "FLORIDA LOCAL INLAND FREIGHT"
INTERSTATE_INLAND_FREIGHT = "INTERSTATE INLAND FREIGHT"
INTERSTATE_DRAYAGE_SERVICE_TYPE = "DRAYAGE."


def ensure_quickapp_quotes_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / _DDL
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
        _drop_legacy_quote_tables(conn)


def _drop_legacy_quote_tables(conn) -> None:
    conn.execute(text("DROP TABLE IF EXISTS quotes_quickapp"))
    conn.execute(text("DROP TABLE IF EXISTS quotes_consolidated"))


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
