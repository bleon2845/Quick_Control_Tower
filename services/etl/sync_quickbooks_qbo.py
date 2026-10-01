"""
ETL diario QuickBooks Online P&L Detail → ``quickbooks`` (mismo pipeline que Analysis).

No sustituye el cargue de emergencia en Settings. El Excel de solo ingresos
no borra costos/gastos que dejó este job.

Ejecución:
  python -m services.etl.sync_quickbooks_qbo
"""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv

    try:
        load_dotenv(_PROJECT_ROOT / ".env")
    except UnicodeDecodeError:
        load_dotenv(_PROJECT_ROOT / ".env", encoding="cp1252")
except ImportError:
    pass

from services.api.quickbooks_reports import fetch_quickbooks_report
from services.etl.sync_run_log import PIPELINE_QUICKBOOKS_QBO, register_etl_sync
from services.finance_analytics_refresh import refresh_all_quickbooks_derived_analytics
from services.finance_business_line import assign_business_line, assign_name_customer
from services.finance_db import sync_quickbooks_entity_range
from services.finance_quickbooks_qbo_mapper import (
    flatten_quickbooks_report,
    qbo_detail_to_register_rows,
)
from services.finance_quickbooks_sync_window import quickbooks_qbo_sync_windows
from services.quickbooks_config import (
    REPORT_PROFIT_AND_LOSS_DETAIL,
    load_quickbooks_settings,
    resolve_companies,
)


def _log(msg: str) -> None:
    print(msg, flush=True)


def _apply_register_transforms(frame: pd.DataFrame) -> pd.DataFrame:
    if frame is None or frame.empty:
        return frame
    return assign_name_customer(assign_business_line(frame))


def _fetch_company_window(
    settings: Any,
    company: Any,
    *,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    payload = fetch_quickbooks_report(
        settings,
        company,
        report_name=REPORT_PROFIT_AND_LOSS_DETAIL,
        start_date=start_date,
        end_date=end_date,
    )
    rows = flatten_quickbooks_report(
        payload,
        entity=company.entity,
        realm_id=company.realm_id,
        report_name=REPORT_PROFIT_AND_LOSS_DETAIL,
        start_date=start_date,
        end_date=end_date,
    )
    register_rows = qbo_detail_to_register_rows(rows)
    if not register_rows:
        return pd.DataFrame()
    return pd.DataFrame(register_rows)


def _invalidate_finance_cache() -> None:
    try:
        from api.app.services.finance.response_cache import (
            invalidate_finance_response_cache,
        )

        invalidate_finance_response_cache()
    except Exception as exc:
        _log(f"Finance cache invalidate skipped: {exc}")


def run_sync(
    *,
    today: date | None = None,
    company_key: str | None = None,
    triggered_by: str = "manual",
) -> int:
    day = today or date.today()
    windows = quickbooks_qbo_sync_windows(day)
    settings = load_quickbooks_settings()
    companies = resolve_companies(settings, company_key)

    _log(
        f"\nQBO P&L ETL - env={settings.environment} windows="
        + ", ".join(f"{start} -> {end}" for start, end in windows)
        + "\n"
    )
    t0 = time.perf_counter()
    total = 0
    affected: set[tuple[int, int]] = set()
    try:
        for company in companies:
            for start_date, end_date in windows:
                _log(f"  -> {company.entity} {start_date} -> {end_date}")
                frame = _fetch_company_window(
                    settings,
                    company,
                    start_date=start_date,
                    end_date=end_date,
                )
                transformed = _apply_register_transforms(frame)
                result = sync_quickbooks_entity_range(
                    transformed if transformed is not None else pd.DataFrame(),
                    entity=company.entity,
                    start_date=start_date,
                    end_date=end_date,
                )
                total += result.inserted
                affected.add((start_date.year, start_date.month))
                _log(f"    filas: {result.inserted:,}")

        if affected:
            counts = refresh_all_quickbooks_derived_analytics(
                affected_periods=affected,
            )
            _log(f"Analytics: {counts}")
        _invalidate_finance_cache()
        register_etl_sync(
            PIPELINE_QUICKBOOKS_QBO,
            status="success",
            rows_upserted=total,
            triggered_by=triggered_by,
        )
        _log(
            f"\nSYNC QBO P&L OK - filas={total:,}; "
            f"total {time.perf_counter() - t0:.1f}s\n"
        )
        return total
    except Exception as exc:
        register_etl_sync(
            PIPELINE_QUICKBOOKS_QBO,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    run_sync()
    raise SystemExit(0)
