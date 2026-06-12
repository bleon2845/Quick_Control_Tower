"""Periodo de análisis, token de caché y estado de datos para la vista Finances."""

from __future__ import annotations

import calendar
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_db import load_finance_snapshot_meta
from services.finance_multisuser import format_snapshot_sync_caption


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
        ) OR EXISTS (
            SELECT 1 FROM quotes_consolidated LIMIT 1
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
    ``quickbooks_analytics`` o ``quotes_consolidated``.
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
            UNION ALL
            SELECT year AS year_val, month AS month_val, 3 AS priority
            FROM quotes_consolidated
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


def _period_has_source_rows(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
) -> bool:
    db = eng or engine
    sql = text(
        """
        SELECT EXISTS (
            SELECT 1
            FROM quickbooks
            WHERE EXTRACT(YEAR FROM date)::int = :year
              AND EXTRACT(MONTH FROM date)::int = :month
        ) OR EXISTS (
            SELECT 1
            FROM bi_smart_services_report_all
            WHERE fecha_solicitud IS NOT NULL
              AND EXTRACT(YEAR FROM fecha_solicitud)::int = :year
              AND EXTRACT(MONTH FROM fecha_solicitud)::int = :month
        ) AS has_rows
        """
    )
    try:
        with db.connect() as conn:
            return bool(
                conn.execute(sql, {"year": int(year), "month": int(month)}).scalar()
            )
    except Exception:
        return False


def resolve_default_analysis_period(
    month_options: list[tuple[int, int, str]],
    *,
    selected_label: str | None = None,
    eng: Engine | None = None,
) -> str:
    """
    Elige la etiqueta de mes de análisis por defecto.

    Prioridad: selección válida en sesión → último análisis → primer mes con
    datos en quickbooks/BI Smart → mes calendario actual (si está en opciones).
    """
    if not month_options:
        today = datetime.now()
        return _period_label(today.year, today.month)

    labels = [label for _, _, label in month_options]
    label_by_period = {(y, m): label for y, m, label in month_options}

    if selected_label and selected_label in labels:
        return selected_label

    last_analysis = load_last_analysis_period(eng=eng)
    if last_analysis is not None:
        last_label = label_by_period.get(last_analysis)
        if last_label:
            return last_label

    for year, month, label in month_options:
        if _period_has_source_rows(year, month, eng=eng):
            return label

    today = datetime.now()
    for idx, (year, month, _) in enumerate(month_options):
        if year == today.year and month == today.month:
            return labels[idx]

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
           OR pipeline = 'bi_smart_services_report_all'
        """
    )
    try:
        with db.connect() as conn:
            stamp = conn.execute(etl_sql).scalar()
        if stamp:
            parts.append(f"etl:{stamp}")
    except Exception:
        pass

    return "|".join(parts) if parts else "empty"


def _format_timestamp(value: Any) -> str:
    if value is None:
        return "?"
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value)


def build_finance_data_status(*, eng: Engine | None = None) -> str:
    """Texto corto para el banner de frescura de datos."""
    db = eng or engine
    segments: list[str] = ["Data from PostgreSQL"]

    try:
        meta = load_finance_snapshot_meta(eng=db)
        snapshot_caption = format_snapshot_sync_caption(meta)
        if snapshot_caption and "No finance snapshots" not in snapshot_caption:
            segments.append(snapshot_caption.replace("**", ""))
    except Exception:
        segments.append("QuickBooks / Primus sync status unavailable")

    last_analysis = load_last_analysis_period(eng=db)
    if last_analysis is not None:
        year, month = last_analysis
        segments.append(f"Last Analysis: {calendar.month_name[month]} {year}")

    etl_sql = text(
        """
        SELECT started_at, status
        FROM etl_sync_run
        WHERE pipeline = 'bi_smart_services_report_all'
        ORDER BY started_at DESC
        LIMIT 1
        """
    )
    try:
        with db.connect() as conn:
            row = conn.execute(etl_sql).mappings().first()
        if row is not None:
            stamp = _format_timestamp(row["started_at"])
            status = str(row["status"] or "").strip()
            suffix = f" ({status})" if status else ""
            segments.append(f"BI Smart ETL: {stamp}{suffix}")
    except Exception:
        pass

    return " · ".join(segments)
