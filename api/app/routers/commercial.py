"""Commercial API routes — Commercial KPIs dashboard."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from api.app.services.commercial.charts_service import build_commercial_charts
from api.app.services.commercial.common import BlockFilterParams, CommercialFilterParams, FreqCode
from api.app.services.commercial.data_service import (
    invalidate_commercial_data_cache,
)
from api.app.services.commercial.meta_service import build_commercial_meta
from api.app.services.commercial.response_cache import invalidate_commercial_response_cache
from api.app.services.commercial.summary_service import build_commercial_summary
from api.app.services.commercial.tables_service import TableKey, build_commercial_table, build_commercial_tables_meta
from api.app.services.kpi.observability import record_latency_ms

router = APIRouter(
    prefix="/commercial",
    tags=["commercial"],
    dependencies=[Depends(require_page_access("commercial"))],
)


def _block_params(
    *,
    year: str,
    month: str,
    day: str,
    freq: FreqCode,
    probability: str = "Todos",
) -> BlockFilterParams:
    return BlockFilterParams(
        year=year,
        month=month,
        day=day,
        freq=freq,
        probability=probability,
    )


def _filter_params(
    openYear: str = Query("Todos"),
    openMonth: str = Query("Todos"),
    openDay: str = Query("Todos"),
    openFreq: FreqCode = Query("M"),
    openProbability: str = Query("Todos"),
    closedYear: str = Query("Todos"),
    closedMonth: str = Query("Todos"),
    closedDay: str = Query("Todos"),
    closedFreq: FreqCode = Query("M"),
    prospectingFreq: Literal["D", "W", "M"] = Query("D"),
) -> CommercialFilterParams:
    return CommercialFilterParams(
        open_block=_block_params(
            year=openYear,
            month=openMonth,
            day=openDay,
            freq=openFreq,
            probability=openProbability,
        ),
        closed_block=_block_params(
            year=closedYear,
            month=closedMonth,
            day=closedDay,
            freq=closedFreq,
            probability="Todos",
        ),
        prospecting_freq=prospectingFreq,
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


@router.post("/cache/invalidate")
def invalidate_commercial_cache(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, bool]:
    del auth
    invalidate_commercial_response_cache()
    invalidate_commercial_data_cache()
    return {"ok": True}


@router.get("/meta")
def commercial_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    return build_commercial_meta()


@router.get("/summary")
def commercial_summary(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[CommercialFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_commercial_summary(params)


@router.get("/charts")
def commercial_charts(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[CommercialFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_commercial_charts(params)


@router.get("/tables/meta")
def commercial_tables_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[CommercialFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_commercial_tables_meta(params)


@router.get("/tables")
def commercial_tables(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[CommercialFilterParams, Depends(_filter_params)],
    table: TableKey = Query("priority_work"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
) -> dict:
    del auth
    return build_commercial_table(params, table=table, page=page, page_size=page_size)


@router.get("/stream")
async def commercial_stream(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[CommercialFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    del auth

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()

        t0 = time.perf_counter()
        summary = build_commercial_summary(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="commercial_summary")
        yield _sse_event("summary", summary)
        if summary.get("empty"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="commercial_stream")
            return

        t0 = time.perf_counter()
        charts = build_commercial_charts(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="commercial_charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables_meta = build_commercial_tables_meta(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="commercial_tables_meta")
        yield _sse_event("tables_meta", tables_meta)
        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="commercial_stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
