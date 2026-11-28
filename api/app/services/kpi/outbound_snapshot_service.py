"""Outbound KPI dashboard snapshots."""

from __future__ import annotations

import gc
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.engine import Engine

from api.app.services.kpi.cache_keys import versioned_snapshot_key
from api.app.services.kpi.common import KpiFilterParams
from api.app.services.kpi.outbound_service import (
    build_outbound_charts,
    build_outbound_meta,
    build_outbound_summary,
    build_outbound_tables_meta,
)
from api.app.services.kpi.snapshot_common import get_snapshot_build_user
from api.app.services.snapshot.keys import kpi_filter_json, kpi_snapshot_key_for_dataset
from api.app.services.snapshot.observability import record_snapshot_build_duration
from api.app.services.snapshot.store import read_snapshot_stream_sections, upsert_snapshot_section
from api.app.services.snapshot.tokens import module_source_token
from services.app_auth_store import AppUser

logger = logging.getLogger("qct.kpi.outbound.snapshot")

COLOMBIA_TZ = ZoneInfo("America/Bogota")

KPI_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_MONTH_INDEX = {name: index for index, name in enumerate(KPI_MONTH_NAMES, start=1)}

DEFAULT_OUTBOUND_SNAPSHOT_CLIENTS = ("All", "BENECASA", "LANDERS", "SALONIN")

SNAPSHOT_PENDING_MESSAGE = (
    "Outbound KPIs are built once a day after the first Mintsoft orders sync "
    "(06:00 Colombia)."
)


def operational_kpi_year_month(
    now: datetime | None = None,
) -> tuple[str, str]:
    """Year/month the Outbound UI opens (Colombia calendar, same as ``currentKpiYearMonth``)."""
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    local = clock.astimezone(COLOMBIA_TZ)
    return str(local.year), KPI_MONTH_NAMES[local.month - 1]


def outbound_snapshot_clients() -> list[str]:
    raw = (os.environ.get("QCT_OUTBOUND_SNAPSHOT_CLIENTS") or "").strip()
    if not raw:
        return list(DEFAULT_OUTBOUND_SNAPSHOT_CLIENTS)
    names = [part.strip().upper() for part in raw.split(",") if part.strip()]
    if not names:
        return list(DEFAULT_OUTBOUND_SNAPSHOT_CLIENTS)
    if "ALL" in names:
        names = ["All"] + [name for name in names if name != "ALL"]
    else:
        names = ["All", *names]
    seen: set[str] = set()
    ordered: list[str] = []
    for name in names:
        key = name.upper()
        if key in seen:
            continue
        seen.add(key)
        ordered.append("All" if key == "ALL" else name)
    return ordered


def default_outbound_snapshot_params(
    now: datetime | None = None,
) -> list[KpiFilterParams]:
    year, month = operational_kpi_year_month(now)
    return [
        KpiFilterParams(
            year=year,
            month=month,
            period="All",
            client=client,
            data_source="postgresql",
        )
        for client in outbound_snapshot_clients()
    ]


def is_daily_outbound_snapshot_filter(
    params: KpiFilterParams,
    now: datetime | None = None,
) -> bool:
    year, month = operational_kpi_year_month(now)
    client = (params.client or "All").strip()
    allowed = {name.upper() for name in outbound_snapshot_clients()}
    return (
        params.year == year
        and params.month == month
        and client.upper() in allowed
    )


def allow_live_outbound_rebuild(
    params: KpiFilterParams,
    now: datetime | None = None,
) -> bool:
    """All (and the daily snapshot clients for the default month) never rebuild in the API."""
    client = (params.client or "All").strip()
    if client.upper() == "ALL":
        return False
    return not is_daily_outbound_snapshot_filter(params, now)


def outbound_snapshot_pending_payload(user: AppUser) -> dict[str, Any]:
    return {
        "empty": True,
        "snapshot": True,
        "snapshotPending": True,
        "message": SNAPSHOT_PENDING_MESSAGE,
        "meta": build_outbound_meta(user),
    }


def _period_parts(params: KpiFilterParams) -> tuple[int | None, int | None]:
    year = int(params.year) if str(params.year).isdigit() else None
    month = _MONTH_INDEX.get(str(params.month))
    return year, month


def build_outbound_snapshots_for_filters(
    params: KpiFilterParams,
    *,
    user: AppUser | None = None,
    eng: Engine | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    build_user = user or get_snapshot_build_user()
    key = versioned_snapshot_key(kpi_snapshot_key_for_dataset("outbound", params, tab="total"))
    token = module_source_token("outbound")
    filters = kpi_filter_json(params, tab="total")
    period_year, period_month = _period_parts(params)

    summary = build_outbound_summary(build_user, params)
    charts = build_outbound_charts(build_user, params)
    tables_meta = build_outbound_tables_meta(build_user, params)

    for section, payload in (
        ("summary", summary),
        ("charts", charts),
        ("tables_meta", tables_meta),
    ):
        upsert_snapshot_section(
            module="outbound",
            snapshot_key=key,
            section=section,
            payload=payload,
            filter_json=filters,
            source_token=token,
            period_year=period_year,
            period_month=period_month,
            eng=eng,
        )

    elapsed_ms = (time.perf_counter() - started) * 1000
    record_snapshot_build_duration(module="outbound", duration_ms=elapsed_ms)
    return {
        "snapshotKey": key,
        "filters": filters,
        "sections": 3,
        "durationMs": round(elapsed_ms, 2),
    }


def build_all_outbound_snapshots(*, eng: Engine | None = None) -> list[dict[str, Any]]:
    """Build current Colombia month for All, then BENECASA / LANDERS / SALONIN."""
    from api.app.services.kpi.data_cache import invalidate_analytics_cache

    results: list[dict[str, Any]] = []
    user = get_snapshot_build_user()
    params_list = default_outbound_snapshot_params()
    params_list.sort(key=lambda item: 1 if item.client.upper() == "ALL" else 0)

    for params in params_list:
        try:
            invalidate_analytics_cache("outbound")
            gc.collect()
            results.append(
                build_outbound_snapshots_for_filters(params, user=user, eng=eng)
            )
        except Exception as exc:
            logger.exception(
                "Outbound snapshot build failed year=%s month=%s client=%s",
                params.year,
                params.month,
                params.client,
            )
            results.append(
                {
                    "error": str(exc),
                    "filters": kpi_filter_json(params, tab="total"),
                }
            )
        finally:
            invalidate_analytics_cache("outbound")
            gc.collect()
    return results


def read_outbound_snapshot_stream(
    params: KpiFilterParams,
) -> dict[str, dict[str, Any] | None]:
    key = versioned_snapshot_key(kpi_snapshot_key_for_dataset("outbound", params, tab="total"))
    token = module_source_token("outbound")
    # Daily views stay valid after later hourly orders ETLs change the analytics token.
    return read_snapshot_stream_sections(
        module="outbound",
        snapshot_key=key,
        expected_token=token,
        require_fresh_token=False,
    )
