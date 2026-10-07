"""DDL for warehouse tariff and ASN pallet columns."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

_SCRIPTS = (
    Path(__file__).resolve().parents[1] / "scripts" / "085_warehouse_billing.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "086_asn_pallet_sizes.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "087_warehouse_storage.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "088_warehouse_storage_etl_date.sql",
)


def _sql_statements(sql: str) -> list[str]:
    kept: list[str] = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        kept.append(line)
    body = "\n".join(kept)
    return [stmt.strip() for stmt in body.split(";") if stmt.strip()]


def _ensure_storage_etl_date_pk(conn) -> None:
    exists = conn.execute(text("SELECT to_regclass('warehouse_storage_location')")).scalar()
    if not exists:
        return
    pk_name = conn.execute(
        text(
            """
            SELECT c.conname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = current_schema()
              AND t.relname = 'warehouse_storage_location'
              AND c.contype = 'p'
            """
        )
    ).scalar()
    pk_cols = conn.execute(
        text(
            """
            SELECT a.attname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            JOIN unnest(c.conkey) WITH ORDINALITY AS cols(attnum, ord) ON true
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = cols.attnum
            WHERE n.nspname = current_schema()
              AND t.relname = 'warehouse_storage_location'
              AND c.contype = 'p'
            ORDER BY cols.ord
            """
        )
    ).fetchall()
    columns = [str(row[0]).lower() for row in pk_cols]
    if columns == ["etl_date", "client_id", "product_in_location_id"]:
        return
    conn.execute(
        text(
            """
            DELETE FROM warehouse_storage_location AS a
            USING warehouse_storage_location AS b
            WHERE a.etl_date IS NOT NULL
              AND a.etl_date = b.etl_date
              AND a.client_id = b.client_id
              AND a.product_in_location_id = b.product_in_location_id
              AND (
                a.captured_at < b.captured_at
                OR (a.captured_at = b.captured_at AND a.ctid < b.ctid)
              )
            """
        )
    )
    conn.execute(text("ALTER TABLE warehouse_storage_location ALTER COLUMN etl_date SET NOT NULL"))
    if pk_name:
        conn.execute(text(f'ALTER TABLE warehouse_storage_location DROP CONSTRAINT IF EXISTS "{pk_name}"'))
    conn.execute(
        text(
            """
            ALTER TABLE warehouse_storage_location
            ADD PRIMARY KEY (etl_date, client_id, product_in_location_id)
            """
        )
    )


def ensure_warehouse_billing_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    with db.begin() as conn:
        for path in _SCRIPTS:
            body = path.read_text(encoding="utf-8")
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))
        _ensure_storage_etl_date_pk(conn)
