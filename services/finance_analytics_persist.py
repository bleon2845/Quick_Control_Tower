"""Persistencia en lote para tablas de analytics financieros."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import OperationalError


def finance_db_operational_hint(error: OperationalError) -> str:
    """Mensaje legible para fallos de conexión PostgreSQL."""
    msg = str(error).lower()
    if "could not translate host name" in msg or "name or service not known" in msg:
        return (
            "No se pudo resolver el host de PostgreSQL. Revise **DATABASE_URL** en "
            ".streamlit/secrets.toml: debe apuntar a la base del proyecto (p. ej. "
            "usa_operation), no al host de BI Smart (bi-smart...). BI Smart solo se "
            "usa con BI_SMART_DATABASE_URL para el ETL de servicios."
        )
    if "server closed the connection" in msg:
        return (
            "El servidor PostgreSQL cerró la conexión durante la escritura. "
            "Se reintentó con inserción en lote; si persiste, compruebe VPN/red o "
            "reduzca el volumen cargando el histórico por partes."
        )
    return str(error)


def delete_analytics_month(
    conn: Connection,
    table: str,
    *,
    year: int,
    month: int,
) -> None:
    conn.execute(
        text(f"DELETE FROM {table} WHERE year = :year AND month = :month"),
        {"year": int(year), "month": int(month)},
    )


def bulk_upsert_records(conn: Connection, upsert_sql, records: list[dict]) -> None:
    """``executemany`` vía SQLAlchemy (lista de parámetros en una sola operación)."""
    if records:
        conn.execute(upsert_sql, records)
