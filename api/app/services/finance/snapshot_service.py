"""Finance dashboard snapshot build and read."""

from __future__ import annotations

import logging
import time
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from api.app.services.finance.cache_keys import (
    FINANCE_PAYLOAD_FALLBACK_VERSIONS,
    FINANCE_PAYLOAD_VERSION,
)
from api.app.services.finance.charts_service import build_finance_charts
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.summary_service import build_finance_summary
from api.app.services.finance.tables_service import build_finance_tables_meta
from api.app.services.snapshot.keys import finance_filter_json, finance_snapshot_key
from api.app.services.snapshot.observability import record_snapshot_build_duration
from api.app.services.snapshot.store import (
    read_snapshot_section,
    read_snapshot_stream_sections,
    upsert_snapshot_section,
)
from api.app.services.snapshot.tokens import module_source_token
from services.database import engine

logger = logging.getLogger("qct.finance.snapshot")

DEFAULT_FINANCE_FILTERS = FinanceFilterParams(
    year=0,
    month=0,
    business_line="All",
    bdm="All",
    customer="All",
)


def discover_finance_snapshot_periods(*, eng: Engine | None = None) -> list[tuple[int, int]]:
    """Distinct analysis periods with persisted analytics."""
    db = eng or engine
    sql = text(
        """
        SELECT DISTINCT year_val, month_val
        FROM (
            SELECT analysis_year AS year_val, analysis_month AS month_val
            FROM quickapp_analytics
            UNION
            SELECT year AS year_val, month AS month_val
            FROM quickbooks_analytics
        ) periods
        ORDER BY year_val DESC, month_val DESC
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).all()
        return [(int(y), int(m)) for y, m in rows]
    except Exception:
        logger.exception("Failed discovering finance snapshot periods")
        return []


def filter_recent_periods(
    periods: list[tuple[int, int]],
    *,
    months_back: int,
    today: date | None = None,
) -> list[tuple[int, int]]:
    """Keep the current calendar month and the previous ``months_back`` months."""
    cap = max(0, int(months_back))
    anchor = today or date.today()
    allowed: set[tuple[int, int]] = set()
    year, month = anchor.year, anchor.month
    for _ in range(cap + 1):
        allowed.add((year, month))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return [period for period in periods if period in allowed]


def finance_response_snapshot_key(
    params: FinanceFilterParams,
    *,
    version: str | None = None,
) -> str:
    """La versión del JSON entra en la clave. Un despliegue no lee filas del formato anterior."""
    payload_version = version or FINANCE_PAYLOAD_VERSION
    return f"{payload_version}:{finance_snapshot_key(params)}"


def finance_snapshot_lookup_keys(params: FinanceFilterParams) -> list[str]:
    """Claves a probar: versión actual, anteriores y la clave sin prefijo (snapshots viejos)."""
    base = finance_snapshot_key(params)
    keys = [f"{FINANCE_PAYLOAD_VERSION}:{base}"]
    for version in FINANCE_PAYLOAD_FALLBACK_VERSIONS:
        keys.append(f"{version}:{base}")
    keys.append(base)
    seen: set[str] = set()
    ordered: list[str] = []
    for key in keys:
        if key in seen:
            continue
        seen.add(key)
        ordered.append(key)
    return ordered


def finance_params_for_period(year: int, month: int) -> FinanceFilterParams:
    return FinanceFilterParams(
        year=year,
        month=month,
        business_line="All",
        bdm="All",
        customer="All",
    )


def build_finance_snapshots_for_period(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
) -> dict[str, Any]:
    """Build and persist summary, charts, tables_meta for one period."""
    started = time.perf_counter()
    params = finance_params_for_period(year, month)
    key = finance_response_snapshot_key(params)
    token = module_source_token("finance")
    filters = finance_filter_json(params)

    summary = build_finance_summary(params)
    charts = build_finance_charts(params)
    tables_meta = build_finance_tables_meta(params)

    for section, payload in (
        ("summary", summary),
        ("charts", charts),
        ("tables_meta", tables_meta),
    ):
        upsert_snapshot_section(
            module="finance",
            snapshot_key=key,
            section=section,
            payload=payload,
            filter_json=filters,
            source_token=token,
            period_year=year,
            period_month=month,
            eng=eng,
        )

    elapsed_ms = (time.perf_counter() - started) * 1000
    record_snapshot_build_duration(module="finance", duration_ms=elapsed_ms)
    return {
        "year": year,
        "month": month,
        "snapshotKey": key,
        "sections": 3,
        "durationMs": round(elapsed_ms, 2),
    }


def build_all_finance_snapshots(
    *,
    periods: list[tuple[int, int]] | None = None,
    months_back: int | None = None,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    targets = periods if periods is not None else discover_finance_snapshot_periods(eng=eng)
    if months_back is not None:
        targets = filter_recent_periods(targets, months_back=months_back)
    results: list[dict[str, Any]] = []
    for year, month in targets:
        try:
            results.append(build_finance_snapshots_for_period(year, month, eng=eng))
        except Exception as exc:
            logger.exception("Finance snapshot failed for %s/%s", year, month)
            results.append({"year": year, "month": month, "error": str(exc)})
    return results


def read_finance_snapshot_or_build(
    params: FinanceFilterParams,
    section: str,
    *,
    builder: Any,
) -> dict[str, Any]:
    """Read snapshot section; fallback to v1 builder on miss."""
    key = finance_response_snapshot_key(params)
    token = module_source_token("finance")
    cached = read_snapshot_section(
        module="finance",
        snapshot_key=key,
        section=section,
        expected_token=token,
    )
    if cached is not None:
        return {**cached, "snapshot": True}
    logger.info("Finance snapshot miss for %s — falling back to live build", section)
    result = builder()
    if isinstance(result, dict):
        return {**result, "snapshot": False}
    return result


def read_finance_snapshot_stream(
    params: FinanceFilterParams,
) -> dict[str, dict[str, Any] | None]:
    token = module_source_token("finance")
    empty: dict[str, dict[str, Any] | None] = {
        "summary": None,
        "charts": None,
        "tables_meta": None,
    }
    current_key = finance_response_snapshot_key(params)
    for key in finance_snapshot_lookup_keys(params):
        sections = read_snapshot_stream_sections(
            module="finance",
            snapshot_key=key,
            expected_token=token,
            require_fresh_token=False,
        )
        if sections.get("summary") is not None:
            if key != current_key:
                logger.info(
                    "Finance snapshot miss for %s; serving fallback %s",
                    current_key,
                    key,
                )
            return sections
        empty = sections
    return empty
