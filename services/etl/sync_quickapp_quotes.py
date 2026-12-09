"""
Extrae cotizaciones desde BI Smart (``quotations_report_all``) y carga ``quickapp_quotes``.

Filtro aplicado:
  - FLORIDA LOCAL INLAND FREIGHT: todas las filas del mes
  - INTERSTATE INLAND FREIGHT: solo service_type = 'DRAYAGE.'
  - quote_date dentro del mes de análisis (year/month)
"""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from services.bi_smart_config import require_bi_smart_database_url
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.sync_run_log import (
    PIPELINE_QUICKAPP_QUOTES,
    register_etl_sync,
)
from services.finance_quickapp_quotes import (
    FLORIDA_LOCAL_INLAND_FREIGHT,
    INTERSTATE_DRAYAGE_SERVICE_TYPE,
    INTERSTATE_INLAND_FREIGHT,
    ensure_quickapp_quotes_schema,
    resolve_quickapp_quote_bl,
)
from services.secrets_env import get_config_value, sanitize_bi_smart_source_relation

_DEFAULT_SOURCE_TABLE = "quotations_report_all"

_TABLE_EXISTS_SQL = text(
    """
    SELECT 1
    FROM information_schema.tables
    WHERE table_schema = :schema_name
      AND table_name = :table_name
    LIMIT 1
    """
)

_TABLE_LOCATIONS_SQL = text(
    """
    SELECT table_schema
    FROM information_schema.tables
    WHERE table_name = :table_name
    ORDER BY
      CASE WHEN table_schema = 'public' THEN 0 ELSE 1 END,
      table_schema
    """
)

_TABLE_LOCATIONS_FLEX_SQL = text(
    """
    SELECT schemaname AS table_schema, tablename AS table_name
    FROM pg_catalog.pg_tables
    WHERE lower(tablename) = lower(:table_name)
    ORDER BY
      CASE WHEN schemaname = 'public' THEN 0 ELSE 1 END,
      schemaname
    """
)

_TABLE_CANDIDATES_SQL = text(
    """
    SELECT schemaname AS table_schema, tablename AS table_name
    FROM pg_catalog.pg_tables
    WHERE lower(tablename) LIKE '%quotation%'
       OR lower(tablename) LIKE '%quote%'
    ORDER BY schemaname, tablename
    LIMIT 25
    """
)

_DELETE_PERIOD_SQL = text(
    """
    DELETE FROM staging.quickapp_quote
    WHERE year = :year
      AND month = :month
    """
)

_INSERT_SQL = text(
    """
    INSERT INTO staging.quickapp_quote (
        service_line,
        service_type,
        bl,
        quote_date,
        year,
        month,
        row_payload,
        synced_at
    )
    VALUES (
        :service_line,
        :service_type,
        :bl,
        :quote_date,
        :year,
        :month,
        CAST(:row_payload AS jsonb),
        now()
    )
    """
)


def _log(msg: str) -> None:
    print(msg, flush=True)


def _safe_conn_label(url: str) -> str:
    parsed = make_url(url)
    user = parsed.username or "?"
    host = parsed.host or "?"
    port = parsed.port or "?"
    db = parsed.database or "?"
    return f"{user}@{host}:{port}/{db}"


def _assert_source_is_not_target(source_url: str) -> None:
    target_url = getattr(engine, "url", None)
    if not target_url:
        return
    source = make_url(source_url)
    target = make_url(str(target_url))
    same = (
        (source.host or "").lower() == (target.host or "").lower()
        and int(source.port or 5432) == int(target.port or 5432)
        and (source.database or "").lower() == (target.database or "").lower()
        and (source.username or "").lower() == (target.username or "").lower()
    )
    if same:
        raise RuntimeError(
            "La conexión fuente BI Smart coincide con la base destino del proyecto. "
            f"Origen={_safe_conn_label(source_url)}; "
            f"Destino={_safe_conn_label(str(target_url))}. "
            "Configure BI_SMART_DATABASE_URL (o BI_SMART_DB_*) apuntando a la base real "
            f"donde existe public.{_DEFAULT_SOURCE_TABLE}."
        )


def _resolve_source_table(conn) -> tuple[str, str]:
    table_name = (
        get_config_value("BI_SMART_QUOTATIONS_SOURCE_TABLE", default=_DEFAULT_SOURCE_TABLE)
        or _DEFAULT_SOURCE_TABLE
    )
    schema_name = get_config_value("BI_SMART_QUOTATIONS_SOURCE_SCHEMA") or get_config_value(
        "BI_SMART_SOURCE_SCHEMA"
    )
    if schema_name:
        exists = conn.execute(
            _TABLE_EXISTS_SQL,
            {"schema_name": schema_name, "table_name": table_name},
        ).scalar()
        if not exists:
            raise RuntimeError(
                f"No existe la tabla fuente {schema_name}.{table_name}. "
                "Ajuste BI_SMART_QUOTATIONS_SOURCE_SCHEMA / BI_SMART_QUOTATIONS_SOURCE_TABLE."
            )
        return sanitize_bi_smart_source_relation(schema_name, table_name)

    rows = conn.execute(_TABLE_LOCATIONS_SQL, {"table_name": table_name}).mappings().all()
    if rows:
        return sanitize_bi_smart_source_relation(rows[0]["table_schema"], table_name)

    rows_flex = conn.execute(
        _TABLE_LOCATIONS_FLEX_SQL, {"table_name": table_name}
    ).mappings().all()
    if rows_flex:
        return sanitize_bi_smart_source_relation(
            rows_flex[0]["table_schema"],
            rows_flex[0]["table_name"],
        )

    candidates = conn.execute(_TABLE_CANDIDATES_SQL).mappings().all()
    if not candidates:
        raise RuntimeError(
            f"No existe la tabla fuente '{table_name}' en la base BI Smart. "
            "Defina BI_SMART_QUOTATIONS_SOURCE_SCHEMA / BI_SMART_QUOTATIONS_SOURCE_TABLE."
        )
    sample = ", ".join(
        f"{row['table_schema']}.{row['table_name']}" for row in candidates[:10]
    )
    raise RuntimeError(
        f"No existe la tabla fuente '{table_name}' en la base BI Smart. "
        f"Tablas candidatas detectadas: {sample}. "
        "Defina BI_SMART_QUOTATIONS_SOURCE_SCHEMA / BI_SMART_QUOTATIONS_SOURCE_TABLE."
    )


def _build_source_query(schema_name: str, table_name: str, *, year: int, month: int):
    schema_name, table_name = sanitize_bi_smart_source_relation(schema_name, table_name)
    return text(
        f"""
        SELECT
            s.service_line,
            s.service_type,
            s.quote_date::date AS quote_date,
            to_jsonb(s) AS row_payload
        FROM "{schema_name}"."{table_name}" AS s
        WHERE (
            s.service_line = :florida_line
            OR (
                s.service_line = :interstate_line
                AND s.service_type = :interstate_service_type
            )
        )
          AND s.quote_date >= make_date(:year, :month, 1)
          AND s.quote_date < make_date(:year, :month, 1) + INTERVAL '1 month'
        """
    ).bindparams(
        florida_line=FLORIDA_LOCAL_INLAND_FREIGHT,
        interstate_line=INTERSTATE_INLAND_FREIGHT,
        interstate_service_type=INTERSTATE_DRAYAGE_SERVICE_TYPE,
        year=int(year),
        month=int(month),
    )


def _load_source_rows(*, year: int, month: int) -> tuple[list[dict], str]:
    source_url = require_bi_smart_database_url()
    _assert_source_is_not_target(source_url)
    _log(f"Conexion fuente BI Smart: {_safe_conn_label(source_url)}")
    source_engine = create_engine(source_url, pool_pre_ping=True)
    try:
        with source_engine.connect() as conn:
            schema_name, table_name = _resolve_source_table(conn)
            source_query = _build_source_query(
                schema_name,
                table_name,
                year=int(year),
                month=int(month),
            )
            rows = conn.execute(source_query).mappings().all()
    except OperationalError as exc:
        raise RuntimeError(
            "No se pudo conectar a BI Smart. Verifique credenciales en "
            "BI_SMART_DATABASE_URL o BI_SMART_DB_HOST/USER/PASSWORD/NAME/PORT."
        ) from exc
    return [dict(r) for r in rows], f"{schema_name}.{table_name}"


def _default_sync_period() -> tuple[int, int]:
    today = date.today()
    return today.year, today.month


def run_sync(
    *,
    year: int | None = None,
    month: int | None = None,
    triggered_by: str = "manual",
) -> int:
    sync_year, sync_month = (
        (int(year), int(month))
        if year is not None and month is not None
        else _default_sync_period()
    )
    batch_id = uuid4()
    try:
        _log("Asegurando esquema destino quickapp_quotes...")
        ensure_quickapp_quotes_schema(engine)

        _log(
            "Extrayendo quotations_report_all desde base bi_smart "
            f"(periodo {sync_year}-{sync_month:02d}; FL completo; "
            f"Interstate DRAYAGE.; quote_date en mes)..."
        )
        source_rows, source_table = _load_source_rows(year=sync_year, month=sync_month)
        _log(f"Tabla fuente detectada: {source_table}")
        _log(f"Filas extraidas: {len(source_rows)}")

        payload = [
            {
                "service_line": row.get("service_line") or "",
                "service_type": row.get("service_type") or "",
                "bl": resolve_quickapp_quote_bl(
                    row.get("service_line"),
                    row.get("service_type"),
                ),
                "quote_date": row.get("quote_date"),
                "year": sync_year,
                "month": sync_month,
                "row_payload": dumps_jsonb(row.get("row_payload") or {}),
            }
            for row in source_rows
        ]

        with engine.begin() as conn:
            conn.execute(
                _DELETE_PERIOD_SQL,
                {"year": sync_year, "month": sync_month},
            )
            if payload:
                conn.execute(_INSERT_SQL, payload)

        from services.finance_quickapp_quotes_analytics import (
            refresh_quickapp_quotes_analytics_for_period,
        )

        analytics_rows = refresh_quickapp_quotes_analytics_for_period(
            year=sync_year,
            month=sync_month,
            eng=engine,
        )
        _log(f"Analytics OK quickapp_quotes_analytics: {analytics_rows} filas")

        register_etl_sync(
            PIPELINE_QUICKAPP_QUOTES,
            status="success",
            rows_upserted=len(payload),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        _log(f"SYNC OK quickapp_quotes: {len(payload)} filas")
        return len(payload)
    except Exception as exc:
        register_etl_sync(
            PIPELINE_QUICKAPP_QUOTES,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass
    run_sync()
