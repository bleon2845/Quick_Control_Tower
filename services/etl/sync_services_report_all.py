"""
Extrae servicios desde BI Smart y carga snapshot local.

Filtro aplicado:
  - services_lines_name IN ('FLORIDA LOCAL INLAND FREIGHT', 'INTERSTATE INLAND FREIGHT')
  - Fecha de solicitud desde primer día del mes anterior hasta ayer (inclusive)
"""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.engine import make_url

from services.bi_smart_config import require_bi_smart_database_url
from services.secrets_env import get_config_value, sanitize_bi_smart_source_relation
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.schema_bootstrap import ensure_bi_smart_services_report_schema
from services.etl.sync_run_log import (
    PIPELINE_BI_SMART_SERVICES_REPORT,
    register_etl_sync,
)

BI_SMART_SOURCE_DATE_COLUMN = "Fecha de solicitud"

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
    WHERE lower(tablename) LIKE '%service%'
       OR lower(tablename) LIKE '%report%'
    ORDER BY schemaname, tablename
    LIMIT 25
    """
)

_TRUNCATE_SQL = text("TRUNCATE TABLE bi_smart_services_report_all")

_INSERT_SQL = text(
    """
    INSERT INTO bi_smart_services_report_all (
        fecha_solicitud,
        services_lines_name,
        estado,
        invoicing_status,
        row_payload,
        synced_at
    )
    VALUES (
        :fecha_solicitud,
        :services_lines_name,
        :estado,
        :invoicing_status,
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
            "donde existe public.services_report_all."
        )


def _resolve_source_table(conn) -> tuple[str, str]:
    table_name = get_config_value("BI_SMART_SOURCE_TABLE", default="services_report_all") or "services_report_all"
    schema_name = get_config_value("BI_SMART_SOURCE_SCHEMA")
    if schema_name:
        exists = conn.execute(
            _TABLE_EXISTS_SQL,
            {"schema_name": schema_name, "table_name": table_name},
        ).scalar()
        if not exists:
            raise RuntimeError(
                f"No existe la tabla fuente {schema_name}.{table_name}. "
                "Ajuste BI_SMART_SOURCE_SCHEMA / BI_SMART_SOURCE_TABLE."
            )
        return sanitize_bi_smart_source_relation(schema_name, table_name)

    rows = conn.execute(_TABLE_LOCATIONS_SQL, {"table_name": table_name}).mappings().all()
    if rows:
        resolved_schema = rows[0]["table_schema"]
        return sanitize_bi_smart_source_relation(resolved_schema, table_name)

    rows_flex = conn.execute(
        _TABLE_LOCATIONS_FLEX_SQL, {"table_name": table_name}
    ).mappings().all()
    if rows_flex:
        resolved_schema = rows_flex[0]["table_schema"]
        resolved_table = rows_flex[0]["table_name"]
        return sanitize_bi_smart_source_relation(resolved_schema, resolved_table)

    candidates = conn.execute(_TABLE_CANDIDATES_SQL).mappings().all()
    if not candidates:
        raise RuntimeError(
            f"No existe la tabla fuente '{table_name}' en la base BI Smart. "
            "Defina BI_SMART_SOURCE_SCHEMA / BI_SMART_SOURCE_TABLE."
        )
    sample = ", ".join(
        f"{row['table_schema']}.{row['table_name']}" for row in candidates[:10]
    )
    raise RuntimeError(
        f"No existe la tabla fuente '{table_name}' en la base BI Smart. "
        f"Tablas candidatas detectadas: {sample}. "
        "Defina BI_SMART_SOURCE_SCHEMA / BI_SMART_SOURCE_TABLE con uno de esos nombres."
    )


def fecha_solicitud_etl_upper_bound_sql(date_col: str = BI_SMART_SOURCE_DATE_COLUMN) -> str:
    """Límite superior exclusivo: inicio del día actual (incluye todo el día anterior)."""
    return f's."{date_col}" < current_date'


def _build_source_query(schema_name: str, table_name: str):
    schema_name, table_name = sanitize_bi_smart_source_relation(schema_name, table_name)
    date_col = BI_SMART_SOURCE_DATE_COLUMN
    upper_bound = fecha_solicitud_etl_upper_bound_sql(date_col)
    return text(
        f"""
        SELECT
            s."{date_col}" AS fecha_solicitud,
            s.services_lines_name,
            COALESCE(s."Estado", '') AS estado,
            COALESCE(s."Invoicing status", '') AS invoicing_status,
            to_jsonb(s) AS row_payload
        FROM "{schema_name}"."{table_name}" AS s
        WHERE s.services_lines_name IN (
            'FLORIDA LOCAL INLAND FREIGHT',
            'INTERSTATE INLAND FREIGHT'
        )
          AND s."{date_col}" >= date_trunc('month', current_date - INTERVAL '1 month')
          AND {upper_bound}
        ORDER BY s."{date_col}" DESC
        """
    )


def _load_source_rows() -> tuple[list[dict], str]:
    source_url = require_bi_smart_database_url()
    _assert_source_is_not_target(source_url)
    _log(f"Conexion fuente BI Smart: {_safe_conn_label(source_url)}")
    source_engine = create_engine(source_url, pool_pre_ping=True)
    try:
        with source_engine.connect() as conn:
            schema_name, table_name = _resolve_source_table(conn)
            source_query = _build_source_query(schema_name, table_name)
            rows = conn.execute(source_query).mappings().all()
    except OperationalError as exc:
        raise RuntimeError(
            "No se pudo conectar a BI Smart. Verifique credenciales en "
            "BI_SMART_DATABASE_URL o BI_SMART_DB_HOST/USER/PASSWORD/NAME/PORT."
        ) from exc
    return [dict(r) for r in rows], f"{schema_name}.{table_name}"


def run_sync(*, triggered_by: str = "manual") -> int:
    batch_id = uuid4()
    try:
        _log("Asegurando esquema destino bi_smart_services_report_all...")
        ensure_bi_smart_services_report_schema(engine)

        _log(
            "Extrayendo services_report_all desde base bi_smart "
            "(mes anterior hasta ayer, Fecha de solicitud)..."
        )
        source_rows, source_table = _load_source_rows()
        _log(f"Tabla fuente detectada: {source_table}")
        _log(f"Filas extraidas: {len(source_rows)}")

        payload = [
            {
                "fecha_solicitud": row.get("fecha_solicitud"),
                "services_lines_name": row.get("services_lines_name"),
                "estado": row.get("estado"),
                "invoicing_status": row.get("invoicing_status"),
                "row_payload": dumps_jsonb(row.get("row_payload") or {}),
            }
            for row in source_rows
        ]

        with engine.begin() as conn:
            conn.execute(_TRUNCATE_SQL)
            if payload:
                conn.execute(_INSERT_SQL, payload)

        register_etl_sync(
            PIPELINE_BI_SMART_SERVICES_REPORT,
            status="success",
            rows_upserted=len(payload),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        _log(f"SYNC OK bi_smart_services_report_all: {len(payload)} filas")
        return len(payload)
    except Exception as exc:
        register_etl_sync(
            PIPELINE_BI_SMART_SERVICES_REPORT,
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
