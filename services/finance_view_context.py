"""Periodo de análisis, token de caché y estado de datos para la vista Finances."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_quickbooks_sync_window import (
    PREVIOUS_MONTH_OVERLAP_DAY,
    previous_calendar_month,
)
from services.etl.sync_run_log import (
    PIPELINE_BI_SMART_SERVICES_REPORT,
    PIPELINE_FINANCE_ANALYSIS,
    PIPELINE_FINANCE_PRIMUS_FILE,
    PIPELINE_MINTSOFT_ASN,
    PIPELINE_MINTSOFT_ORDERS,
    PIPELINE_PRIMUS_API_EXTRACT,
    PIPELINE_PRIMUS_FINANCE_DAILY,
    PIPELINE_QUICKAPP_QUOTES,
    PIPELINE_QUICKBOOKS_QBO,
    PIPELINE_WAREHOUSE_STORAGE,
)
from services.finance_db import load_finance_snapshot_meta

# Bigin no entra: PROSP. 90% queda el de las 05:20. Un Bigin a las 13:30/18:30
# no debe invalidar las vistas JSON ni forzar recálculo en vivo de Finances.
FINANCE_REFRESH_TOKEN_ETL_PIPELINES: tuple[str, ...] = (
    PIPELINE_BI_SMART_SERVICES_REPORT,
    PIPELINE_FINANCE_PRIMUS_FILE,
    PIPELINE_QUICKBOOKS_QBO,
    PIPELINE_PRIMUS_FINANCE_DAILY,
)

_CO_TZ = ZoneInfo("America/Bogota")


def finance_db_has_view_data(*, eng: Engine | None = None) -> bool:
    """True si hay filas en al menos una tabla fuente o derivada de la vista."""
    db = eng or engine
    sql = text(
        """
        SELECT EXISTS (
            SELECT 1 FROM quickbooks LIMIT 1
        ) OR EXISTS (
            SELECT 1 FROM primus LIMIT 1
        ) OR EXISTS (
            SELECT 1 FROM bi_smart_services_report_all LIMIT 1
        ) OR EXISTS (
            SELECT 1 FROM quickbooks_analytics LIMIT 1
        ) AS has_data
        """
    )
    try:
        with db.connect() as conn:
            return bool(conn.execute(sql).scalar())
    except Exception:
        return False


def load_last_analysis_period(*, eng: Engine | None = None) -> tuple[int, int] | None:
    """
    Periodo más reciente con análisis persistido.

    Prioridad: ``quickapp_analytics`` (solo se escribe en Analysis), luego
    ``quickbooks_analytics``.
    """
    db = eng or engine
    sql = text(
        """
        SELECT year_val, month_val
        FROM (
            SELECT
                analysis_year AS year_val,
                analysis_month AS month_val,
                1 AS priority
            FROM quickapp_analytics
            UNION ALL
            SELECT year AS year_val, month AS month_val, 2 AS priority
            FROM quickbooks_analytics
        ) periods
        ORDER BY priority ASC, year_val DESC, month_val DESC
        LIMIT 1
        """
    )
    try:
        with db.connect() as conn:
            row = conn.execute(sql).mappings().first()
        if row is None:
            return None
        return int(row["year_val"]), int(row["month_val"])
    except Exception:
        return None


def _period_label(year: int, month: int) -> str:
    return f"{calendar.month_name[month]} {year}"


def colombia_today() -> date:
    return datetime.now(_CO_TZ).date()


def calendar_default_analysis_period(today: date | None = None) -> tuple[int, int]:
    """
    Misma regla que la ventana QBO: días 1–10 (Colombia) abren el mes anterior;
    desde el día 11, el mes calendario actual.
    """
    day = today or colombia_today()
    if day.day <= PREVIOUS_MONTH_OVERLAP_DAY:
        return previous_calendar_month(day)
    return day.year, day.month


def resolve_default_analysis_period(
    month_options: list[tuple[int, int, str]],
    *,
    selected_label: str | None = None,
    today: date | None = None,
    eng: Engine | None = None,
) -> str:
    """
    Elige la etiqueta de mes de análisis por defecto.

    Prioridad: selección válida en sesión → regla ETL día 10 (Colombia) →
    mes calendario actual si está en opciones → primera opción.
    El último Analysis ya no define el default: los ETL diarios son la fuente.
    """
    del eng
    day = today or colombia_today()
    year, month = calendar_default_analysis_period(day)

    if not month_options:
        return _period_label(year, month)

    labels = [label for _, _, label in month_options]
    label_by_period = {(y, m): label for y, m, label in month_options}

    if selected_label and selected_label in labels:
        return selected_label

    default_label = label_by_period.get((year, month))
    if default_label:
        return default_label

    current_label = label_by_period.get((day.year, day.month))
    if current_label:
        return current_label

    return labels[0]


def get_finance_refresh_token(*, eng: Engine | None = None) -> str:
    """Token para invalidar caché cuando cambian sync, analytics o ETL."""
    db = eng or engine
    parts: list[str] = []

    try:
        meta = load_finance_snapshot_meta(eng=db)
        sync_stamps = [
            str(item.get("synced_at") or "")
            for item in meta.values()
            if item.get("synced_at") is not None
        ]
        if sync_stamps:
            parts.append(f"sync:{max(sync_stamps)}")
    except Exception:
        pass

    analytics_sql = text(
        """
        SELECT COALESCE(
            MAX(updated_at)::text,
            ''
        ) AS stamp
        FROM (
            SELECT updated_at FROM quickapp_analytics
            UNION ALL
            SELECT updated_at FROM quickbooks_analytics
            UNION ALL
            SELECT updated_at FROM quickapp_service_classification
        ) stamps
        """
    )
    try:
        with db.connect() as conn:
            stamp = conn.execute(analytics_sql).scalar()
        if stamp:
            parts.append(f"analytics:{stamp}")
    except Exception:
        pass

    etl_sql = text(
        """
        SELECT COALESCE(MAX(started_at)::text, '') AS stamp
        FROM etl_sync_run
        WHERE pipeline LIKE 'finance_analysis_%'
           OR pipeline IN :pipelines
        """
    ).bindparams(bindparam("pipelines", expanding=True))
    try:
        with db.connect() as conn:
            stamp = conn.execute(
                etl_sql,
                {"pipelines": list(FINANCE_REFRESH_TOKEN_ETL_PIPELINES)},
            ).scalar()
        if stamp:
            parts.append(f"etl:{stamp}")
    except Exception:
        pass

    try:
        from services.finance_closed_month import closed_months_refresh_stamp

        closed_stamp = closed_months_refresh_stamp(eng=db)
        if closed_stamp:
            parts.append(f"closed:{closed_stamp}")
    except Exception:
        pass

    try:
        from services.finance_budget import load_budget_refresh_stamp

        budget_stamp = load_budget_refresh_stamp(eng=db)
        if budget_stamp:
            parts.append(f"budget:{budget_stamp}")
    except Exception:
        pass

    return "|".join(parts) if parts else "empty"


PIPELINE_FINANCE_QUICKBOOKS = f"{PIPELINE_FINANCE_ANALYSIS}_quickbooks"

_QUICKBOOKS_PIPELINES = (
    PIPELINE_QUICKBOOKS_QBO,
    PIPELINE_FINANCE_QUICKBOOKS,
)
_PRIMUS_PIPELINES = (
    PIPELINE_PRIMUS_FINANCE_DAILY,
    PIPELINE_PRIMUS_API_EXTRACT,
    PIPELINE_FINANCE_PRIMUS_FILE,
)
_QUICKAPP_PIPELINES = (
    PIPELINE_BI_SMART_SERVICES_REPORT,
    PIPELINE_QUICKAPP_QUOTES,
)
_INBOUND_PIPELINES = (PIPELINE_MINTSOFT_ASN,)
_OUTBOUND_PIPELINES = (PIPELINE_MINTSOFT_ORDERS,)
_STORAGE_PIPELINES = (PIPELINE_WAREHOUSE_STORAGE,)
_AUTOMATIC_PIPELINES = frozenset(
    {
        PIPELINE_QUICKBOOKS_QBO,
        PIPELINE_PRIMUS_FINANCE_DAILY,
        PIPELINE_PRIMUS_API_EXTRACT,
        PIPELINE_BI_SMART_SERVICES_REPORT,
        PIPELINE_QUICKAPP_QUOTES,
        PIPELINE_MINTSOFT_ASN,
        PIPELINE_MINTSOFT_ORDERS,
        PIPELINE_WAREHOUSE_STORAGE,
    }
)


def _format_timestamp(value: Any) -> str:
    if value is None:
        return "?"
    if hasattr(value, "strftime"):
        dt = value
        if getattr(dt, "tzinfo", None) is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(_CO_TZ).strftime("%Y-%m-%d %H:%M")
    text_value = str(value).strip()
    if "T" in text_value:
        text_value = text_value.replace("T", " ", 1)
    return text_value[:16] if len(text_value) >= 16 else text_value


def _normalize_run_status(status: str | None) -> str:
    raw = str(status or "").strip().lower()
    if raw in {"success", "completed"}:
        return "success"
    return "failed"


def _update_mode(pipeline: str | None, triggered_by: str | None) -> str:
    pipeline_key = str(pipeline or "").strip()
    trigger = str(triggered_by or "").strip().lower()
    if pipeline_key in _AUTOMATIC_PIPELINES or trigger == "scheduler":
        return "Automatically Update"
    return "Manual Update"


def _latest_etl_run(
    pipelines: tuple[str, ...],
    *,
    eng: Engine | None = None,
) -> dict[str, Any] | None:
    if not pipelines:
        return None
    db = eng or engine
    sql = text(
        """
        SELECT pipeline, started_at, finished_at, status, triggered_by
        FROM etl_sync_run
        WHERE pipeline IN :pipelines
          AND status IN ('success', 'error')
        ORDER BY COALESCE(finished_at, started_at) DESC
        LIMIT 1
        """
    ).bindparams(bindparam("pipelines", expanding=True))
    with db.connect() as conn:
        row = conn.execute(sql, {"pipelines": list(pipelines)}).mappings().first()
    return dict(row) if row is not None else None


def _format_source_status(
    label: str,
    *,
    mode: str,
    stamp: str,
    status: str,
) -> str:
    return f"{label}: {mode} ({stamp}) ({status})"


def _source_status_from_run(label: str, run: dict[str, Any]) -> str:
    stamp = _format_timestamp(run.get("finished_at") or run.get("started_at"))
    return _format_source_status(
        label,
        mode=_update_mode(str(run.get("pipeline") or ""), str(run.get("triggered_by") or "")),
        stamp=stamp,
        status=_normalize_run_status(str(run.get("status") or "")),
    )


def _safe_latest_etl_run(
    pipelines: tuple[str, ...],
    *,
    eng: Engine | None = None,
) -> dict[str, Any] | None:
    try:
        return _latest_etl_run(pipelines, eng=eng)
    except Exception:
        return None


def build_finance_data_status(*, eng: Engine | None = None) -> str:
    """Banner de frescura: modo Manual/Automatic y success/failed por fuente."""
    db = eng or engine
    segments: list[str] = []
    try:
        snapshot_meta = load_finance_snapshot_meta(eng=db)
    except Exception:
        snapshot_meta = {}

    qb_run = _safe_latest_etl_run(_QUICKBOOKS_PIPELINES, eng=db)
    if qb_run is not None:
        segments.append(_source_status_from_run("QuickBooks", qb_run))
    else:
        qb_meta = snapshot_meta.get("quickbooks") or {}
        if qb_meta.get("synced_at") is not None:
            segments.append(
                _format_source_status(
                    "QuickBooks",
                    mode="Manual Update",
                    stamp=_format_timestamp(qb_meta.get("synced_at")),
                    status="success",
                )
            )

    primus_run = _safe_latest_etl_run(_PRIMUS_PIPELINES, eng=db)
    if primus_run is not None:
        segments.append(_source_status_from_run("Primus", primus_run))

    quickapp_run = _safe_latest_etl_run(_QUICKAPP_PIPELINES, eng=db)
    if quickapp_run is not None:
        segments.append(_source_status_from_run("QuickApp", quickapp_run))

    return " · ".join(segments)


def build_warehouse_data_status(*, eng: Engine | None = None) -> str:
    """Banner de frescura de Billing: Inbound, Outbound y Storage."""
    db = eng or engine
    segments: list[str] = []
    for label, pipelines in (
        ("Inbound", _INBOUND_PIPELINES),
        ("Outbound", _OUTBOUND_PIPELINES),
        ("Storage", _STORAGE_PIPELINES),
    ):
        run = _safe_latest_etl_run(pipelines, eng=db)
        if run is not None:
            segments.append(_source_status_from_run(label, run))
    return " · ".join(segments)
