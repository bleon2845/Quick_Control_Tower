"""
Registro unificado de ejecuciones ETL en ``etl_sync_run``.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from uuid import UUID

from sqlalchemy import Engine, text

from services.database import engine

logger = logging.getLogger("qct.etl.sync_run")

_FOLLOW_UP_STALE_RUNNING_S = 12 * 60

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
PIPELINE_QUICKBOOKS_QBO = "quickbooks_qbo"
PIPELINE_WAREHOUSE_STORAGE = "warehouse_storage"
PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS = "finance_dashboard_snapshots"
PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS = "outbound_dashboard_snapshots"
PIPELINE_WAREHOUSE_HOURLY_EMAIL = "warehouse_hourly_email"


def _iso_utc(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)
        return value.isoformat()
    return str(value)


def serialize_etl_last_sync(row: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Normalize an ``etl_sync_run`` row for UI ``lastSync`` payloads."""
    if row is None:
        return None
    return {
        "finishedAt": _iso_utc(row.get("finished_at")),
        "rowsUpserted": int(row.get("rows_upserted") or 0),
        "status": str(row.get("status") or ""),
    }


def serialize_etl_run(row: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Fila de ``etl_sync_run`` para la vista de estado (fechas ISO UTC)."""
    if row is None:
        return None
    error = row.get("error_message")
    triggered = row.get("triggered_by")
    payload: dict[str, Any] = {
        "status": str(row.get("status") or ""),
        "startedAt": _iso_utc(row.get("started_at")),
        "finishedAt": _iso_utc(row.get("finished_at")),
        "rowsUpserted": int(row.get("rows_upserted") or 0),
        "errorMessage": None if error is None else str(error),
        "triggeredBy": None if triggered is None else str(triggered),
    }
    if row.get("id") is not None:
        payload["id"] = int(row["id"])
    if row.get("pipeline") is not None:
        payload["pipeline"] = str(row["pipeline"])
    return payload


def duration_seconds(started: datetime | None, finished: datetime | None) -> int | None:
    """Segundos entre fin e inicio. Negativo o incompleto queda vacío."""
    if not isinstance(started, datetime) or not isinstance(finished, datetime):
        return None
    try:
        seconds = (finished - started).total_seconds()
    except TypeError:
        return None
    if seconds < 0:
        return None
    return int(seconds)


def with_duration(payload: Mapping[str, Any], started: datetime | None, finished: datetime | None) -> dict[str, Any]:
    """Copia la corrida y agrega ``durationSeconds``. Las marcas de tiempo se quedan."""
    enriched = dict(payload)
    enriched["durationSeconds"] = duration_seconds(started, finished)
    return enriched


def get_pipeline_last_sync(pipeline: str, *, eng: Engine | None = None) -> dict[str, Any] | None:
    """Latest ETL run for a pipeline (date/time for Inbound, Outbound, Commercial)."""
    db = eng or engine
    try:
        with db.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT finished_at, rows_upserted, status
                    FROM etl_sync_run
                    WHERE pipeline = :pipeline
                    ORDER BY finished_at DESC NULLS LAST
                    LIMIT 1
                    """
                ),
                {"pipeline": pipeline},
            ).mappings().first()
    except Exception:
        logger.exception("Failed to read last sync for pipeline %s", pipeline)
        return None
    return serialize_etl_last_sync(dict(row) if row is not None else None)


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


def _as_utc(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def begin_etl_sync(
    pipeline: str,
    *,
    triggered_by: str = "manual",
    batch_id: UUID | str | None = None,
    eng: Engine | None = None,
) -> None:
    """Inserta ``running`` y cierra corridas ``running`` previas como interrumpidas."""
    db = eng or engine
    batch = str(batch_id) if batch_id is not None else None
    with db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE etl_sync_run
                SET status = 'error',
                    finished_at = now(),
                    error_message = COALESCE(
                        error_message,
                        'Interrupted: process exited before completion'
                    )
                WHERE pipeline = :pipeline
                  AND status = 'running'
                  AND finished_at IS NULL
                """
            ),
            {"pipeline": pipeline},
        )
        conn.execute(
            text(
                """
                INSERT INTO etl_sync_run (
                    pipeline,
                    batch_id,
                    status,
                    triggered_by
                )
                VALUES (
                    :pipeline,
                    :batch_id,
                    'running',
                    :triggered_by
                )
                """
            ),
            {
                "pipeline": pipeline,
                "batch_id": batch,
                "triggered_by": triggered_by,
            },
        )


def finish_etl_sync(
    pipeline: str,
    *,
    status: str,
    rows_upserted: int = 0,
    error_message: str | None = None,
    triggered_by: str = "manual",
    batch_id: UUID | str | None = None,
    eng: Engine | None = None,
) -> None:
    """Cierra la fila ``running`` de ``batch_id``; si no existe, inserta el cierre."""
    db = eng or engine
    batch = str(batch_id) if batch_id is not None else None
    with db.begin() as conn:
        result = conn.execute(
            text(
                """
                UPDATE etl_sync_run
                SET finished_at = now(),
                    status = :status,
                    rows_upserted = :rows_upserted,
                    error_message = :error_message
                WHERE pipeline = :pipeline
                  AND status = 'running'
                  AND (
                    (:batch_id IS NOT NULL AND batch_id::text = :batch_id)
                    OR (:batch_id IS NULL AND finished_at IS NULL)
                  )
                """
            ),
            {
                "pipeline": pipeline,
                "batch_id": batch,
                "status": status,
                "rows_upserted": rows_upserted,
                "error_message": error_message,
            },
        )
        if result.rowcount:
            return
    register_etl_sync(
        pipeline,
        status=status,
        rows_upserted=rows_upserted,
        error_message=error_message,
        triggered_by=triggered_by,
        batch_id=batch_id,
        eng=eng,
    )


def record_unfinished_etl_failure(
    pipeline: str,
    *,
    error_message: str,
    triggered_by: str = "scheduler",
    eng: Engine | None = None,
) -> None:
    """Cierra ``running`` huérfano; si no hay fila reciente de error, inserta una."""
    db = eng or engine
    with db.begin() as conn:
        result = conn.execute(
            text(
                """
                UPDATE etl_sync_run
                SET status = 'error',
                    finished_at = now(),
                    error_message = COALESCE(error_message, :error_message)
                WHERE pipeline = :pipeline
                  AND status = 'running'
                  AND finished_at IS NULL
                """
            ),
            {"pipeline": pipeline, "error_message": error_message},
        )
        if result.rowcount:
            return
    latest = fetch_recent_runs(limit=1, pipeline=pipeline, eng=eng)
    if latest and latest[0].get("status") == "error" and latest[0].get("finished_at") is not None:
        return
    register_etl_sync(
        pipeline,
        status="error",
        error_message=error_message,
        triggered_by=triggered_by,
        eng=eng,
    )


def orders_new_follow_up_needed(
    *,
    latest_orders: dict[str, Any] | None,
    latest_orders_new: dict[str, Any] | None,
    now: datetime | None = None,
    stale_running_seconds: int = _FOLLOW_UP_STALE_RUNNING_S,
) -> bool:
    """True si ``mintsoft_orders`` OK y ``orders_new`` no cerró success después."""
    if not latest_orders or latest_orders.get("status") != "success":
        return False
    orders_finished = _as_utc(latest_orders.get("finished_at"))
    if orders_finished is None:
        return False
    if latest_orders_new is None:
        return True
    new_status = latest_orders_new.get("status")
    new_started = _as_utc(latest_orders_new.get("started_at"))
    new_finished = _as_utc(latest_orders_new.get("finished_at"))
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    else:
        clock = clock.astimezone(timezone.utc)
    if new_status == "running" and new_finished is None and new_started is not None:
        age_s = (clock - new_started).total_seconds()
        return age_s >= stale_running_seconds
    if (
        new_status == "success"
        and new_finished is not None
        and new_finished >= orders_finished
    ):
        return False
    return True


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
    since: datetime | None = None,
    status: str | None = None,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    """Últimas ejecuciones registradas (para diagnóstico).

    ``since`` filtra ``started_at >= since`` (UTC). ``status`` filtra el cierre
    (``success``, ``error``, ``running``).
    """
    db = eng or engine
    clauses = ["1=1"]
    params: dict[str, Any] = {"limit": limit}
    if pipeline:
        clauses.append("pipeline = :pipeline")
        params["pipeline"] = pipeline
    if errors_only:
        clauses.append("status = 'error'")
    if status:
        clauses.append("status = :status")
        params["status"] = status
    if since is not None:
        clauses.append("started_at >= :since")
        params["since"] = since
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
