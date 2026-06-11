"""Budget Compliance compartido: lectura desde PostgreSQL para todos los usuarios."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy.engine import Engine

from services.finance_customer_analysis import enrich_consolidated_with_customers
from services.finance_db import load_finance_snapshot_meta, load_primus_dataframe
from services.finance_primus_analytics import load_primus_analytics_dataframe
from services.finance_quickapp_analytics import load_quickapp_analytics_dataframe
from services.finance_primus_parser import (
    build_primus_validation_detail,
    summarize_primus_for_income_matrix,
)
from services.finance_register_db import load_consolidated_register_from_db
from services.finance_services_summary import ServicesSummaryResult, run_services_summary


def _primus_totals_from_db(*, eng: Engine | None = None) -> tuple[float, float, pd.DataFrame | None]:
    primus_df = load_primus_dataframe(eng=eng)
    if primus_df.empty:
        return 0.0, 0.0, None
    aprobado, en_ejecucion = summarize_primus_for_income_matrix(primus_df)
    detail = build_primus_validation_detail(primus_df)
    return aprobado, en_ejecucion, detail


def build_services_summary_from_database(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> ServicesSummaryResult:
    """Arma Budget Compliance leyendo QuickBooks, Primus y BI Smart desde BD."""
    consolidated = load_consolidated_register_from_db(eng=eng)
    primus_aprobado, primus_en_ejecucion, primus_detail = _primus_totals_from_db(eng=eng)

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
    try:
        result.quickapp_analytics = load_quickapp_analytics_dataframe(eng=eng)
    except Exception:
        result.quickapp_analytics = None
    return result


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
