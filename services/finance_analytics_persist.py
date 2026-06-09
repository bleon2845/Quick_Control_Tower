"""Persistencia en lote para tablas de analytics financieros."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import OperationalError


from services.secrets_env import describe_database_url


def finance_db_operational_hint(error: OperationalError) -> str:
    """Mensaje legible para fallos de conexión PostgreSQL."""
    msg = str(error).lower()
    target = describe_database_url()
    if "password authentication failed" in msg:
        return (
            "PostgreSQL rechazó usuario/contraseña en **DATABASE_URL** "
            f"({target}). La app ya no usa BI_SMART_DATABASE_URL para Finances. "
            "Actualice la contraseña de **DATABASE_URL** en `.streamlit/secrets.toml` "
            "(base usa_operation) y reinicie Streamlit. Verifique el acceso con pgAdmin "
            "o `python scripts/check_database.py` usando la misma URL."
        )
    if "could not translate host name" in msg or "name or service not known" in msg:
        return (
            "No se pudo conectar a PostgreSQL usando **DATABASE_URL** "
            f"({target}). El host puede llamarse «bi-smart» en RDS; lo importante "
            "es la **base** (p. ej. usa_operation), no BI_SMART_DATABASE_URL. "
            "Compruebe VPN/red/firewall y reinicie Streamlit tras editar secrets."
        )
    if "server closed the connection" in msg:
        return (
            "El servidor PostgreSQL cerró la conexión durante la escritura. "
            "Se reintentó con inserción en lote; si persiste, compruebe VPN/red o "
            "reduzca el volumen cargando el histórico por partes."
        )
    if "deadlock detected" in msg:
        return (
            "Deadlock en PostgreSQL durante la escritura (otra sesión migraba o "
            "actualizaba quickbooks al mismo tiempo). Espere a que termine el "
            "Analysis en curso y vuelva a intentar una sola vez."
        )
    return str(error)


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
    """Ejecuta ``executemany`` en lotes para no saturar la conexión PostgreSQL."""
    if not records:
        return
    size = max(1, int(batch_size))
    for offset in range(0, len(records), size):
        conn.execute(upsert_sql, records[offset : offset + size])


def bulk_execute_records(
    conn: Connection,
    sql,
    records: list[dict],
    *,
    batch_size: int = 500,
) -> None:
    """Alias genérico para INSERT/DELETE parametrizados en lotes."""
    bulk_upsert_records(conn, sql, records, batch_size=batch_size)
