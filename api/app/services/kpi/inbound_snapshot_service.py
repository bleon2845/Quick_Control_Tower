"""Inbound KPI dashboard snapshots."""

from __future__ import annotations

import logging
import time
from typing import Any, Literal

from sqlalchemy.engine import Engine

from api.app.services.kpi.cache_keys import versioned_snapshot_key
from api.app.services.kpi.common import KpiFilterParams
from api.app.services.kpi.inbound_service import (
    build_inbound_charts,
    build_inbound_summary,
    build_inbound_tables_meta,
)
from api.app.services.kpi.snapshot_common import get_snapshot_build_user
from api.app.services.snapshot.keys import kpi_filter_json, kpi_snapshot_key_for_dataset
from api.app.services.snapshot.observability import record_snapshot_build_duration
from api.app.services.snapshot.store import read_snapshot_stream_sections, upsert_snapshot_section
from api.app.services.snapshot.tokens import module_source_token
from services.app_auth_store import AppUser

logger = logging.getLogger("qct.kpi.inbound.snapshot")

InboundTab = Literal["total", "normal", "return"]
INBOUND_TABS: tuple[InboundTab, ...] = ("total", "normal", "return")

DEFAULT_INBOUND_PARAMS = KpiFilterParams(
    year="All",
    month="All",
    period="All",
    client="All",
    data_source="postgresql",
)


def build_inbound_snapshots_for_filters(
    params: KpiFilterParams,
    *,
    tab: InboundTab = "total",
    user: AppUser | None = None,
    eng: Engine | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    build_user = user or get_snapshot_build_user()
    key = versioned_snapshot_key(kpi_snapshot_key_for_dataset("inbound", params, tab=tab))
    token = module_source_token("inbound")
    filters = kpi_filter_json(params, tab=tab)

    summary = build_inbound_summary(build_user, params)
    charts = build_inbound_charts(build_user, params, tab=tab)
    tables_meta = build_inbound_tables_meta(build_user, params, tab=tab)

    for section, payload in (
        ("summary", summary),
        ("charts", charts),
        ("tables_meta", tables_meta),
    ):
        upsert_snapshot_section(
            module="inbound",
            snapshot_key=key,
            section=section,
            payload=payload,
            filter_json=filters,
            source_token=token,
            eng=eng,
        )

    elapsed_ms = (time.perf_counter() - started) * 1000
    record_snapshot_build_duration(module="inbound", duration_ms=elapsed_ms)
    return {
        "snapshotKey": key,
        "tab": tab,
        "filters": filters,
        "sections": 3,
        "durationMs": round(elapsed_ms, 2),
    }


def build_all_inbound_snapshots(*, eng: Engine | None = None) -> list[dict[str, Any]]:
    """Pre-build default company-wide filters for all tabs."""
    results: list[dict[str, Any]] = []
    user = get_snapshot_build_user()
    for tab in INBOUND_TABS:
        try:
            results.append(
                build_inbound_snapshots_for_filters(
                    DEFAULT_INBOUND_PARAMS,
                    tab=tab,
                    user=user,
                    eng=eng,
                )
            )
        except Exception as exc:
            logger.exception("Inbound snapshot failed for tab %s", tab)
            results.append({"tab": tab, "error": str(exc)})
    return results


def read_inbound_snapshot_stream(
    params: KpiFilterParams,
    *,
    tab: str = "total",
) -> dict[str, dict[str, Any] | None]:
    key = versioned_snapshot_key(kpi_snapshot_key_for_dataset("inbound", params, tab=tab))
    token = module_source_token("inbound")
    return read_snapshot_stream_sections(
        module="inbound",
        snapshot_key=key,
        expected_token=token,
    )
