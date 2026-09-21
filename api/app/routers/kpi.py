"""KPI API routes — Inbound & Outbound Customer KPI dashboards."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator, Callable
from functools import partial
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from api.app.dependencies import AuthContext, require_auth_context
from api.app.services.kpi.observability import record_latency_ms, snapshot_metrics
from api.app.services.snapshot.observability import snapshot_metrics as dashboard_snapshot_metrics
from api.app.services.kpi.common import KpiFilterParams, with_kpi_last_sync
from api.app.services.kpi.data_cache import invalidate_analytics_cache
from api.app.services.kpi.inbound_service import (
    build_inbound_charts,
    build_inbound_dashboard,
    build_inbound_detail_table,
    build_inbound_meta,
    build_inbound_summary,
    build_inbound_table,
    build_inbound_tables_meta,
)
from api.app.services.kpi.outbound_service import (
    build_outbound_charts,
    build_outbound_dashboard,
    build_outbound_detail_table,
    build_outbound_in_full_analysis,
    build_outbound_in_full_detail,
    build_outbound_meta,
    build_outbound_summary,
    build_outbound_table,
    build_outbound_tables_meta,
)
from api.app.services.kpi.inbound_snapshot_service import read_inbound_snapshot_stream
from api.app.services.kpi.outbound_snapshot_service import read_outbound_snapshot_stream
from api.app.services.kpi.response_cache import invalidate_response_cache
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ASN, PIPELINE_MINTSOFT_ORDERS

router = APIRouter(prefix="/kpi", tags=["kpi"])


def _filter_params(
    year: str = Query("All"),
    month: str = Query("All"),
    period: str = Query("All"),
    client: str = Query("All"),
) -> KpiFilterParams:
    del period
    return KpiFilterParams(
        year=year,
        month=month,
        period="All",
        client=client,
        data_source="postgresql",
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


async def _kpi_section(section: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run CPU/DB-bound KPI builders off the event loop so /health stays responsive."""
    t0 = time.perf_counter()
    result = await run_in_threadpool(partial(fn, *args, **kwargs))
    record_latency_ms((time.perf_counter() - t0) * 1000, section=section)
    return result


@router.post("/cache/invalidate")
def invalidate_kpi_cache(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    dataset: Annotated[Literal["inbound", "outbound"] | None, Query()] = None,
) -> dict[str, bool]:
    del auth
    invalidate_analytics_cache(dataset)
    invalidate_response_cache(dataset)
    return {"ok": True}


@router.get("/metrics")
def kpi_metrics(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
) -> dict:
    del auth
    return {
        **snapshot_metrics(),
        "dashboardSnapshots": dashboard_snapshot_metrics(),
    }


# --- Inbound ---


@router.get("/inbound/meta")
def inbound_meta(auth: Annotated[AuthContext, Depends(require_auth_context)]) -> dict:
    return build_inbound_meta(auth.user)


@router.get("/inbound/summary")
def inbound_summary(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> dict:
    return build_inbound_summary(auth.user, params)


@router.get("/inbound/charts")
def inbound_charts(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    tab: Literal["total", "normal", "return"] = Query("total"),
) -> dict:
    return build_inbound_charts(auth.user, params, tab=tab)


@router.get("/inbound/tables")
def inbound_tables(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    tab: Literal["total", "normal", "return"] = Query("total"),
    table: Literal["late_asns", "top_products"] = Query("late_asns"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
) -> dict:
    return build_inbound_table(
        auth.user,
        params,
        tab=tab,
        table=table,
        page=page,
        page_size=page_size,
    )


@router.get("/inbound/tables/meta")
def inbound_tables_meta(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    tab: Literal["total", "normal", "return"] = Query("total"),
) -> dict:
    return build_inbound_tables_meta(auth.user, params, tab=tab)


@router.get("/inbound/dashboard")
def inbound_dashboard(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    tab: Literal["total", "normal", "return"] = Query("total"),
) -> dict:
    return build_inbound_dashboard(auth.user, params, tab=tab)


@router.get("/inbound/detail")
def inbound_detail(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
) -> dict:
    return build_inbound_detail_table(auth.user, params, page=page, page_size=page_size)


@router.get("/inbound/stream")
async def inbound_stream(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    tab: Literal["total", "normal", "return"] = Query("total"),
) -> StreamingResponse:
    user = auth.user

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()

        summary = await _kpi_section("summary", build_inbound_summary, user, params)
        yield _sse_event("summary", summary)
        if summary.get("empty") or summary.get("error"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        charts = await _kpi_section("charts", build_inbound_charts, user, params, tab=tab)
        yield _sse_event("charts", charts)

        tables_meta = await _kpi_section(
            "tables_meta", build_inbound_tables_meta, user, params, tab=tab
        )
        yield _sse_event("tables_meta", tables_meta)
        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/inbound/snapshot/stream")
async def inbound_snapshot_stream(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    tab: Literal["total", "normal", "return"] = Query("total"),
) -> StreamingResponse:
    user = auth.user

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()
        cached = await run_in_threadpool(
            partial(read_inbound_snapshot_stream, params, tab=tab)
        )

        t0 = time.perf_counter()
        summary = cached.get("summary") or await _kpi_section(
            "summary", build_inbound_summary, user, params
        )
        if isinstance(summary, dict):
            summary = with_kpi_last_sync(summary, PIPELINE_MINTSOFT_ASN)
        if cached.get("summary"):
            summary = {**summary, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="summary")
        yield _sse_event("summary", summary)
        if summary.get("empty") or summary.get("error"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        t0 = time.perf_counter()
        charts = cached.get("charts") or await _kpi_section(
            "charts", build_inbound_charts, user, params, tab=tab
        )
        if cached.get("charts"):
            charts = {**charts, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables_meta = cached.get("tables_meta") or await _kpi_section(
            "tables_meta", build_inbound_tables_meta, user, params, tab=tab
        )
        if cached.get("tables_meta"):
            tables_meta = {**tables_meta, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="tables_meta")
        yield _sse_event("tables_meta", tables_meta)
        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- Outbound ---


@router.get("/outbound/meta")
def outbound_meta(auth: Annotated[AuthContext, Depends(require_auth_context)]) -> dict:
    return build_outbound_meta(auth.user)


@router.get("/outbound/summary")
def outbound_summary(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> dict:
    return build_outbound_summary(auth.user, params)


@router.get("/outbound/charts")
def outbound_charts(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> dict:
    return build_outbound_charts(auth.user, params)


@router.get("/outbound/tables")
def outbound_tables(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    table: Literal["late_ontime", "late_cutoff"] = Query("late_ontime"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
) -> dict:
    return build_outbound_table(
        auth.user,
        params,
        table=table,
        page=page,
        page_size=page_size,
    )


@router.get("/outbound/tables/meta")
def outbound_tables_meta(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> dict:
    return build_outbound_tables_meta(auth.user, params)


@router.get("/outbound/dashboard")
def outbound_dashboard(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> dict:
    return build_outbound_dashboard(auth.user, params)


@router.get("/outbound/detail")
def outbound_detail(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
) -> dict:
    return build_outbound_detail_table(auth.user, params, page=page, page_size=page_size)


@router.get("/outbound/in-full/analysis")
def outbound_in_full_analysis(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    issue_type: str = Query("All", alias="type"),
    responsible: str = Query("All"),
    status: str = Query("All"),
) -> dict:
    return build_outbound_in_full_analysis(
        auth.user,
        params,
        issue_type=issue_type,
        responsible=responsible,
        status=status,
    )


@router.get("/outbound/in-full/detail")
def outbound_in_full_detail(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
    issue_type: str = Query("All", alias="type"),
    responsible: str = Query("All"),
    status: str = Query("All"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500, alias="pageSize"),
) -> dict:
    return build_outbound_in_full_detail(
        auth.user,
        params,
        issue_type=issue_type,
        responsible=responsible,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.get("/outbound/stream")
async def outbound_stream(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    user = auth.user

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()

        summary = await _kpi_section("summary", build_outbound_summary, user, params)
        yield _sse_event("summary", summary)
        if summary.get("empty") or summary.get("error"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        charts = await _kpi_section("charts", build_outbound_charts, user, params)
        yield _sse_event("charts", charts)

        tables_meta = await _kpi_section("tables_meta", build_outbound_tables_meta, user, params)
        yield _sse_event("tables_meta", tables_meta)
        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/outbound/snapshot/stream")
async def outbound_snapshot_stream(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    params: Annotated[KpiFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    user = auth.user

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()
        cached = await run_in_threadpool(partial(read_outbound_snapshot_stream, params))

        t0 = time.perf_counter()
        summary = cached.get("summary") or await _kpi_section(
            "summary", build_outbound_summary, user, params
        )
        if isinstance(summary, dict):
            summary = with_kpi_last_sync(summary, PIPELINE_MINTSOFT_ORDERS)
        if cached.get("summary"):
            summary = {**summary, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="summary")
        yield _sse_event("summary", summary)
        if summary.get("empty") or summary.get("error"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        t0 = time.perf_counter()
        charts = cached.get("charts") or await _kpi_section(
            "charts", build_outbound_charts, user, params
        )
        if cached.get("charts"):
            charts = {**charts, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables_meta = cached.get("tables_meta") or await _kpi_section(
            "tables_meta", build_outbound_tables_meta, user, params
        )
        if cached.get("tables_meta"):
            tables_meta = {**tables_meta, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="tables_meta")
        yield _sse_event("tables_meta", tables_meta)
        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
