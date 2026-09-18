"""Esquema y constantes del snapshot ``quickapp_quotes`` (ETL BI Smart quotations)."""

from __future__ import annotations

import unicodedata
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_bl_lines import BL_DRAYAGE

_TABLE = "quickapp_quotes"
_DDL = "047_quickapp_quotes.sql"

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
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / _DDL
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    table_stmts = [s for s in statements if s.lstrip().upper().startswith("CREATE TABLE")]
    other_stmts = [s for s in statements if not s.lstrip().upper().startswith("CREATE TABLE")]
    with db.begin() as conn:
        for stmt in table_stmts:
            conn.execute(text(stmt))
        # Existing tables predate ``bl``; add it before CREATE INDEX ON (bl).
        _migrate_quickapp_quotes_bl_column(conn)
        for stmt in other_stmts:
            conn.execute(text(stmt))
        _drop_legacy_quote_tables(conn)


def _migrate_quickapp_quotes_bl_column(conn) -> None:
    exists = conn.execute(
        text(
            """
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'quickapp_quotes'
              AND column_name = 'bl'
            LIMIT 1
            """
        )
    ).scalar()
    if not exists:
        conn.execute(text("ALTER TABLE quickapp_quotes ADD COLUMN bl TEXT"))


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
