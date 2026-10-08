"""Brokerage API routes — Primus shipments control panel."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from api.app.dependencies import AuthContext, require_company_user
from api.app.services.brokerage.common import BrokerageFilterParams, ModeCode, resolve_period
from api.app.services.brokerage.dashboard_service import (
    build_brokerage_charts,
    build_brokerage_meta,
    build_brokerage_summary,
    build_brokerage_tables,
)
from api.app.services.brokerage.data_service import invalidate_brokerage_data_cache
from api.app.services.kpi.observability import record_latency_ms
from services.brokerage_analysis import build_quotes_vs_booked
from services.brokerage_quotes_panel import build_transport_quotes_panel

router = APIRouter(prefix="/brokerage", tags=["brokerage"])


def _filter_params(
    mode: ModeCode = Query("ALL"),
    comercial: str = Query("ALL"),
    client: str = Query("ALL"),
    transitStatus: str = Query("ALL"),
    year: int = Query(0),
    month: int = Query(0),
) -> BrokerageFilterParams:
    return BrokerageFilterParams(
        mode=mode,
        comercial=comercial or "ALL",
        client=client or "ALL",
        transit_status=transitStatus or "ALL",
        year=year or 0,
        month=month or 0,
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


@router.post("/cache/invalidate")
def invalidate_brokerage_cache(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, bool]:
    del auth
    invalidate_brokerage_data_cache()
    return {"ok": True}


@router.get("/meta")
def brokerage_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    return build_brokerage_meta()


@router.get("/summary")
def brokerage_summary(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_brokerage_summary(params)


@router.get("/charts")
def brokerage_charts(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_brokerage_charts(params)


@router.get("/quotes")
def brokerage_quotes(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
    page: int = Query(1, ge=1),
    pageSize: int = Query(100, ge=1, le=200),
) -> dict:
    """Paginated Primus quotes vs booked. Kept off the dashboard stream."""
    del auth
    year, month = resolve_period(params.year, params.month)
    return build_quotes_vs_booked(year=year, month=month, page=page, page_size=pageSize)


@router.get("/quotes-panel")
def brokerage_quotes_panel(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
    page: int = Query(1, ge=1),
    pageSize: int = Query(100, ge=1, le=200),
) -> dict:
    """
    Transport Quotes tab: Primus LTL/FTL + QuickApp Dedicated/Transfer/Drayage
    summary cards and unified homologated quote table.
    """
    del auth
    year, month = resolve_period(params.year, params.month)
    return build_transport_quotes_panel(
        year=year, month=month, page=page, page_size=pageSize
    )


@router.get("/tables")
def brokerage_tables(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_brokerage_tables(params)


@router.get("/stream")
async def brokerage_stream(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    del auth

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()

        t0 = time.perf_counter()
        summary = build_brokerage_summary(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="summary")
        yield _sse_event("summary", summary)

        t0 = time.perf_counter()
        charts = build_brokerage_charts(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables = build_brokerage_tables(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="tables_meta")
        yield _sse_event("tables", tables)

        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
