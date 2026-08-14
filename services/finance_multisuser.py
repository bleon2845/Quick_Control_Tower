"""Budget Compliance compartido: lectura desde PostgreSQL para todos los usuarios."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy.engine import Engine

from services.finance_customer_analysis import enrich_consolidated_with_customers
from services.finance_db import load_finance_snapshot_meta, load_primus_dataframe
from services.finance_primus_analytics import load_primus_analytics_dataframe
from services.finance_quickapp_analytics import (
    load_quickapp_analytics_dataframe,
)
from services.finance_quickapp_service_classification import (
    load_quickapp_service_classification_dataframe,
)
from services.finance_primus_parser import (
    build_primus_validation_detail,
    summarize_primus_for_income_matrix,
    summarize_primus_ftl_for_income_matrix,
)
from services.finance_register_db import load_consolidated_register_from_db
from services.finance_services_summary import (
    ServicesSummaryResult,
    analysis_fecha_solicitud_through_date,
    run_services_summary,
)


def _primus_totals_from_db(
    *, eng: Engine | None = None
) -> tuple[float, float, float, float, pd.DataFrame | None]:
    primus_df = load_primus_dataframe(eng=eng)
    if primus_df.empty:
        return 0.0, 0.0, 0.0, 0.0, None
    aprobado, en_ejecucion = summarize_primus_for_income_matrix(primus_df)
    ftl_aprobado, ftl_en_ejecucion = summarize_primus_ftl_for_income_matrix(primus_df)
    detail = build_primus_validation_detail(primus_df)
    return aprobado, en_ejecucion, ftl_aprobado, ftl_en_ejecucion, detail


def _quickapp_frame_empty(df: pd.DataFrame | None) -> bool:
    return df is None or df.empty


def quickapp_analytics_source_frame(result: ServicesSummaryResult) -> pd.DataFrame:
    """
    Frame a persistir en ``quickapp_analytics``.

    Prefer ``used_in_matrix`` (filas BC). Si está vacío (p. ej. mes ya facturado),
    usa el raw del mes para no dejar analytics vacío y no romper Last Analysis.
    """
    used = result.bi_smart_used_in_matrix
    if used is not None and not used.empty:
        return used
    raw = result.bi_smart_month_raw
    if raw is not None and not raw.empty:
        return raw
    return pd.DataFrame()


def attach_quickapp_details(
    result: ServicesSummaryResult,
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> ServicesSummaryResult:
    """
    Hidrata QuickApp Analytics y Service Classification desde BD compartida.

    Solo lectura: el persist corre en Analysis. Reconstruir aquí bloqueaba el
    dashboard (INSERT lento a ``quickapp_service_classification`` vía RDS).
    """
    try:
        quickapp_analytics = load_quickapp_analytics_dataframe(
            year=year, month=month, eng=eng
        )
        service_classification = load_quickapp_service_classification_dataframe(
            year=year, month=month, eng=eng
        )

        result.quickapp_analytics = (
            quickapp_analytics if not _quickapp_frame_empty(quickapp_analytics) else None
        )
        result.quickapp_service_classification = (
            service_classification
            if not _quickapp_frame_empty(service_classification)
            else None
        )
        result.quickapp_fecha_solicitud_through = analysis_fecha_solicitud_through_date()
    except Exception:
        pass
    return result


def build_services_summary_from_database(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> ServicesSummaryResult:
    """Arma Budget Compliance leyendo QuickBooks, Primus y BI Smart desde BD."""
    consolidated = load_consolidated_register_from_db(eng=eng)
    primus_aprobado, primus_en_ejecucion, primus_ftl_aprobado, primus_ftl_en_ejecucion, primus_detail = (
        _primus_totals_from_db(eng=eng)
    )

    enriched, customer_missing, customer_summary, _customer_bl_summary = (
        enrich_consolidated_with_customers(
            consolidated,
            year=year,
            month=month,
        )
    )

    register_source = enriched if not enriched.empty else consolidated
    result = run_services_summary(
        year=year,
        month=month,
        primus_aprobado=primus_aprobado,
        primus_en_ejecucion=primus_en_ejecucion,
        primus_ftl_aprobado=primus_ftl_aprobado,
        primus_ftl_en_ejecucion=primus_ftl_en_ejecucion,
        primus_detail=primus_detail,
        consolidated_register=register_source,
        eng=eng,
    )
    result.customer_missing = customer_missing
    result.customer_month_summary = customer_summary
    result.consolidated_register = register_source
    try:
        result.primus_analytics = load_primus_analytics_dataframe(eng=eng)
    except Exception:
        result.primus_analytics = None
    return attach_quickapp_details(result, year=year, month=month, eng=eng)


def format_snapshot_sync_caption(meta: dict[str, dict[str, Any]]) -> str:
    """Texto corto con última sincronización por fuente."""
    if not meta:
        return "No finance snapshots synced to the database yet."

    parts: list[str] = []
    for source in ("quickbooks", "primus"):
        item = meta.get(source)
        if not item:
            continue
        synced_at = item.get("synced_at")
        stamp = synced_at.strftime("%Y-%m-%d %H:%M UTC") if synced_at else "?"
        count = int(item.get("row_count") or 0)
        label = "Quick Books" if source == "quickbooks" else "Primus"
        parts.append(f"**{label}:** {count:,} rows · {stamp}")
    return " · ".join(parts) if parts else "No finance snapshots synced to the database yet."
