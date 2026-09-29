"""Persistencia en lote para tablas de analytics financieros."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import OperationalError


from services.secrets_env import describe_database_url


def _operational_error_detail(error: OperationalError) -> str:
    """Texto del driver/servidor (sin perder el mensaje original)."""
    orig = getattr(error, "orig", None)
    if orig is not None:
        orig_text = str(orig).strip()
        if orig_text:
            return orig_text
    return str(error).strip()


def _operational_error_suggestion(msg_lower: str) -> str:
    if "password authentication failed" in msg_lower:
        return (
            "Revise usuario y contraseña en **DATABASE_URL** "
            "Configure `DATABASE_URL` in `.env` and restart the API."
        )
    if (
        "could not translate host name" in msg_lower
        or "name or service not known" in msg_lower
    ):
        return (
            "No se pudo resolver el host: active VPN si aplica, compruebe DNS "
            "y que el firewall permita el puerto PostgreSQL."
        )
    if "connection refused" in msg_lower or "could not connect to server" in msg_lower:
        return (
            "El servidor rechazó la conexión: compruebe host, puerto, VPN y "
            "que la instancia RDS esté accesible."
        )
    if "timeout expired" in msg_lower or "timed out" in msg_lower:
        return (
            "La conexión expiró: compruebe VPN/red y que el puerto no esté "
            "bloqueado por firewall."
        )
    if "ssl" in msg_lower and (
        "required" in msg_lower or "handshake" in msg_lower or "certificate" in msg_lower
    ):
        return (
            "Problema SSL con RDS: en hosts `*.amazonaws.com` la app añade "
            "`sslmode=require`; verifique la URL en **DATABASE_URL**."
        )
    if "database" in msg_lower and "does not exist" in msg_lower:
        return (
            "La base indicada en **DATABASE_URL** no existe en el servidor "
            "(p. ej. debe ser `usa_operation`)."
        )
    if "server closed the connection" in msg_lower:
        return (
            "El servidor cerró la conexión durante la operación; si persiste, "
            "compruebe VPN/red o reduzca el volumen de datos."
        )
    if "deadlock detected" in msg_lower:
        return (
            "Deadlock en PostgreSQL: espere a que termine otro Analysis o ETL "
            "y vuelva a intentar."
        )
    return (
        "Compruebe **DATABASE_URL**, VPN/red y ejecute "
        "`python scripts/check_database.py` con la misma configuración."
    )


def finance_db_operational_hint(error: OperationalError) -> str:
    """Mensaje legible: destino DATABASE_URL + error real + sugerencia."""
    detail = _operational_error_detail(error)
    target = describe_database_url()
    suggestion = _operational_error_suggestion(detail.lower())
    return (
        f"No se pudo usar PostgreSQL vía **DATABASE_URL** ({target}). "
        f"**Error:** {detail} **Sugerencia:** {suggestion}"
    )


def delete_analytics_months(
    conn: Connection,
    table: str,
    periods: Iterable[tuple[int, int]],
) -> None:
    years: list[int] = []
    months: list[int] = []
    for year, month in periods:
        years.append(int(year))
        months.append(int(month))
    if not years:
        return
    conn.execute(
        text(
            f"""
            DELETE FROM {table} AS t
            USING unnest(CAST(:years AS int[]), CAST(:months AS int[])) AS p(y, m)
            WHERE t.year = p.y AND t.month = p.m
            """
        ),
        {"years": years, "months": months},
    )


def quickbooks_period_filter_sql(*, date_column: str = "date") -> str:
    """Fragmento SQL: filtra ``quickbooks`` a meses en ``:years`` / ``:months``."""
    return f"""
      AND EXISTS (
        SELECT 1
        FROM unnest(CAST(:years AS int[]), CAST(:months AS int[])) AS p(y, m)
        WHERE EXTRACT(YEAR FROM {date_column})::int = p.y
          AND EXTRACT(MONTH FROM {date_column})::int = p.m
      )
    """


def quickbooks_income_transaction_filter_sql(
    *,
    type_column: str = "transaction_type",
) -> str:
    """Solo Invoice / Credit Memo / Sales Receipt (FACTURADO y clientes)."""
    return f"""
      AND BTRIM(COALESCE({type_column}, '')) IN (
        'Invoice', 'Credit Memo', 'Sales Receipt'
      )
    """


def periods_to_arrays(
    periods: Iterable[tuple[int, int]],
) -> tuple[list[int], list[int]]:
    years: list[int] = []
    months: list[int] = []
    for year, month in sorted({(int(y), int(m)) for y, m in periods}):
        years.append(year)
        months.append(month)
    return years, months


ProgressCallback = Callable[[str], None]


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


def bulk_upsert_records(
    conn: Connection,
    upsert_sql,
    records: list[dict],
    *,
    batch_size: int = 500,
) -> None:
    """Inserta/actualiza en lotes; usa ``execute_batch`` con psycopg2 cuando puede."""
    if not records:
        return
    size = max(1, int(batch_size))

    dbapi_conn = _dbapi_connection(conn)
    sql_text = _statement_text(upsert_sql)
    if dbapi_conn is not None and sql_text:
        try:
            from psycopg2.extras import execute_batch

            pg_sql = _named_binds_to_pyformat(sql_text)
            cursor = dbapi_conn.cursor()
            try:
                for offset in range(0, len(records), size):
                    execute_batch(
                        cursor,
                        pg_sql,
                        records[offset : offset + size],
                        page_size=size,
                    )
            finally:
                cursor.close()
            return
        except Exception:
            # Fallback to SQLAlchemy executemany below.
            pass

    for offset in range(0, len(records), size):
        conn.execute(upsert_sql, records[offset : offset + size])


def _dbapi_connection(conn: Connection):
    """Raw DB-API connection from a SQLAlchemy Connection, if available."""
    try:
        sync_conn = conn.connection
    except Exception:
        return None
    for attr in ("dbapi_connection", "driver_connection", "connection"):
        raw = getattr(sync_conn, attr, None)
        if raw is not None and hasattr(raw, "cursor"):
            return raw
    return None


def _statement_text(statement) -> str:
    if statement is None:
        return ""
    text_value = getattr(statement, "text", None)
    if isinstance(text_value, str) and text_value.strip():
        return text_value
    return str(statement)


def _named_binds_to_pyformat(sql_text: str) -> str:
    """Convierte binds ``:name`` de SQLAlchemy text() a ``%(name)s`` (psycopg2)."""
    return re.sub(r":([a-zA-Z_][a-zA-Z0-9_]*)", r"%(\1)s", sql_text)

def bulk_execute_records(
    conn: Connection,
    sql,
    records: list[dict],
    *,
    batch_size: int = 500,
) -> None:
    """Alias genérico para INSERT/DELETE parametrizados en lotes."""
    bulk_upsert_records(conn, sql, records, batch_size=batch_size)
