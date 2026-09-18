"""
Registro unificado de ejecuciones ETL en ``etl_sync_run``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, text

from services.database import engine

PIPELINE_BIGIN_DEALS = "bigin_deals"
PIPELINE_BIGIN_ACTIVITIES = "bigin_activities"
PIPELINE_MINTSOFT_CLIENTS = "mintsoft_clients"
PIPELINE_MINTSOFT_ASN = "mintsoft_asn"
PIPELINE_MINTSOFT_ORDERS = "mintsoft_orders"
PIPELINE_MINTSOFT_ORDERS_ANALYTICS = "mintsoft_orders_analytics"
PIPELINE_EASYPOST_WEEKLY_RATES = "easypost_weekly_rates"
PIPELINE_BI_SMART_SERVICES_REPORT = "bi_smart_services_report_all"
PIPELINE_QUICKAPP_QUOTES = "quickapp_quotes"
PIPELINE_MINTSOFT_ORDERS_DOWNLOAD_VALIDATION = "mintsoft_orders_download_validation"
PIPELINE_MINTSOFT_ORDERS_NEW = "mintsoft_orders_new"
PIPELINE_MINTSOFT_ASN_DOWNLOAD_VALIDATION = "mintsoft_asn_download_validation"
PIPELINE_FINANCE_ANALYSIS = "finance_analysis"
PIPELINE_PRIMUS_QUOTES = "primus_quotes"
PIPELINE_PRIMUS_SHIPMENTS = "primus_shipments"
PIPELINE_PRIMUS_SHIPMENTS_ANALYTICS = "primus_shipments_analytics"
PIPELINE_PRIMUS_YTD_BACKFILL = "primus_ytd_backfill"
PIPELINE_PRIMUS_API_EXTRACT = "primus_api_extract"
PIPELINE_PRIMUS_FINANCE_DAILY = "primus_finance_daily"
PIPELINE_FINANCE_PRIMUS_FILE = "finance_primus_file"
PIPELINE_QUICKBOOKS_QBO_EXTRACT_TEST = "quickbooks_qbo_extract_test"


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _sql_statements(sql: str) -> list[str]:
    kept: list[str] = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        kept.append(line)
    body = "\n".join(kept)
    return [s.strip() for s in body.split(";") if s.strip()]


def ensure_etl_log_schema(eng: Engine | None = None) -> None:
    """Crea ``etl_sync_run`` si no existe (idempotente)."""
    db = eng or engine
    path = _project_root() / "scripts" / "011_etl_sync_run.sql"
    if not path.is_file():
        raise FileNotFoundError(f"Missing DDL file: {path}")
    body = path.read_text(encoding="utf-8")
    with db.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def register_etl_sync(
    pipeline: str,
    *,
    status: str,
    rows_upserted: int = 0,
    error_message: str | None = None,
    triggered_by: str = "manual",
    batch_id: UUID | str | None = None,
    eng: Engine | None = None,
) -> None:
    """Inserta una fila de cierre de ejecución (``finished_at = now()``)."""
    db = eng or engine
    with db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO etl_sync_run (
                    pipeline,
                    batch_id,
                    finished_at,
                    status,
                    rows_upserted,
                    error_message,
                    triggered_by
                )
                VALUES (
                    :pipeline,
                    :batch_id,
                    now(),
                    :status,
                    :rows_upserted,
                    :error_message,
                    :triggered_by
                )
                """
            ),
            {
                "pipeline": pipeline,
                "batch_id": str(batch_id) if batch_id is not None else None,
                "status": status,
                "rows_upserted": rows_upserted,
                "error_message": error_message,
                "triggered_by": triggered_by,
            },
        )


def fetch_recent_runs(
    *,
    limit: int = 50,
    pipeline: str | None = None,
    errors_only: bool = False,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    """Últimas ejecuciones registradas (para diagnóstico)."""
    db = eng or engine
    clauses = ["1=1"]
    params: dict[str, Any] = {"limit": limit}
    if pipeline:
        clauses.append("pipeline = :pipeline")
        params["pipeline"] = pipeline
    if errors_only:
        clauses.append("status = 'error'")
    where = " AND ".join(clauses)
    sql = f"""
        SELECT id, pipeline, batch_id, started_at, finished_at,
               status, rows_upserted, error_message, triggered_by
        FROM etl_sync_run
        WHERE {where}
        ORDER BY started_at DESC
        LIMIT :limit
    """
    with db.connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()
    return [dict(r) for r in rows]
