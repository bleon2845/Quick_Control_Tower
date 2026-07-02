"""Outbound KPI dashboard snapshots."""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy.engine import Engine

from api.app.services.kpi.common import KpiFilterParams
from api.app.services.kpi.outbound_service import (
    build_outbound_charts,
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

DEFAULT_OUTBOUND_PARAMS = KpiFilterParams(
    year="All",
    month="All",
    period="All",
    client="All",
    data_source="postgresql",
)


def build_outbound_snapshots_for_filters(
    params: KpiFilterParams,
    *,
    user: AppUser | None = None,
    eng: Engine | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    build_user = user or get_snapshot_build_user()
    key = kpi_snapshot_key_for_dataset("outbound", params, tab="total")
    token = module_source_token("outbound")
    filters = kpi_filter_json(params, tab="total")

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
    results: list[dict[str, Any]] = []
    user = get_snapshot_build_user()
    try:
        results.append(
            build_outbound_snapshots_for_filters(DEFAULT_OUTBOUND_PARAMS, user=user, eng=eng)
        )
    except Exception as exc:
        logger.exception("Outbound snapshot build failed")
        results.append({"error": str(exc)})
    return results


def read_outbound_snapshot_stream(
    params: KpiFilterParams,
) -> dict[str, dict[str, Any] | None]:
    key = kpi_snapshot_key_for_dataset("outbound", params, tab="total")
    token = module_source_token("outbound")
    return read_snapshot_stream_sections(
        module="outbound",
        snapshot_key=key,
        expected_token=token,
    )
