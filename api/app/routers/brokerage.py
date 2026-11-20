"""Brokerage API routes — Primus shipments control panel."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from api.app.routers.public_quotes import _to_input
from api.app.schemas.public_quotes import (
    FreightQuoteNotificationSettingsResponse,
    FreightQuoteNotificationUpdate,
    PublicQuoteCreate,
    PublicQuoteCreated,
)
from api.app.services.brokerage.common import BrokerageFilterParams, ModeCode, resolve_period
from api.app.services.brokerage.dashboard_service import (
    build_brokerage_charts,
    build_brokerage_meta,
    build_brokerage_summary,
    build_brokerage_summary_panel,
    build_brokerage_tables,
)
from api.app.services.brokerage.data_service import invalidate_brokerage_data_cache
from api.app.services.kpi.observability import record_latency_ms
from services.brokerage_analysis import build_quotes_vs_booked
from services.brokerage_quotes_panel import build_transport_quotes_panel
from services.brokerage_services_panel import build_transport_services_panel
from services.freight_quote_notifications import list_quote_notifications, save_quote_notification
from services.public_freight_quotes import (
    PublicQuoteNotFoundError,
    PublicQuoteValidationError,
    get_freight_quote,
    list_freight_quotes,
    update_public_freight_quote,
)

router = APIRouter(
    prefix="/brokerage",
    tags=["brokerage"],
    dependencies=[Depends(require_page_access("brokerage"))],
)


def _filter_params(
    mode: ModeCode = Query("ALL"),
    comercial: str = Query("ALL"),
    client: str = Query("ALL"),
    bdm: str = Query("ALL"),
    assignedBdm: str = Query("ALL"),
    transitStatus: str = Query("ALL"),
    year: int = Query(0),
    month: int = Query(0),
) -> BrokerageFilterParams:
    return BrokerageFilterParams(
        mode=mode,
        comercial=comercial or "ALL",
        client=client or "ALL",
        bdm=bdm or "ALL",
        assigned_bdm=assignedBdm or "ALL",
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


@router.get("/summary-panel")
def brokerage_summary_panel(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
) -> dict:
    """
    Transport Summary: Overall Performance, Services By Stage, Service Lines,
    Revenue & GP By Month, Top Performers and Month Over Month for all five lines.
    """
    del auth
    return build_brokerage_summary_panel(params)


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
        year=year,
        month=month,
        page=page,
        page_size=pageSize,
        mode=params.mode,
    )


@router.get("/services-panel")
def brokerage_services_panel(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[BrokerageFilterParams, Depends(_filter_params)],
    page: int = Query(1, ge=1),
    pageSize: int = Query(100, ge=1, le=200),
) -> dict:
    """
    Transport Summary: Primus + QuickApp executed services with catalog BDM
    enrichment and unmatched-client alert.
    """
    del auth
    year, month = resolve_period(params.year, params.month)
    return build_transport_services_panel(
        year=year,
        month=month,
        page=page,
        page_size=pageSize,
        mode=params.mode,
        bdm=params.bdm,
        assigned_bdm=params.assigned_bdm,
        client=params.client,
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


@router.get("/freight-quote-notifications", response_model=FreightQuoteNotificationSettingsResponse)
def brokerage_freight_quote_notifications(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> FreightQuoteNotificationSettingsResponse:
    del auth
    try:
        return FreightQuoteNotificationSettingsResponse(settings=list_quote_notifications())
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/freight-quote-notifications/{service_type}", response_model=FreightQuoteNotificationSettingsResponse)
def brokerage_save_freight_quote_notification(
    service_type: str,
    body: FreightQuoteNotificationUpdate,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> FreightQuoteNotificationSettingsResponse:
    try:
        save_quote_notification(
            service_type,
            recipients=body.recipients,
            updated_by=auth.user.email,
        )
        return FreightQuoteNotificationSettingsResponse(settings=list_quote_notifications())
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/freight-quotes")
def brokerage_freight_quotes(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    year: Annotated[int, Query(ge=2020, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
    preparer_email: Annotated[str, Query(max_length=254)] = "",
    service_type: Annotated[str, Query(max_length=40)] = "",
) -> dict:
    del auth
    try:
        return list_freight_quotes(
            year=year,
            month=month,
            preparer_email=preparer_email or None,
            service_type=service_type or None,
        )
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/freight-quotes/{quote_number}")
def brokerage_freight_quote(
    quote_number: str,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    try:
        return get_freight_quote(quote_number)
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PublicQuoteNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/freight-quotes/{quote_number}", response_model=PublicQuoteCreated)
def brokerage_update_freight_quote(
    quote_number: str,
    body: PublicQuoteCreate,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> PublicQuoteCreated:
    try:
        stored = update_public_freight_quote(
            quote_number,
            _to_input(body),
            edited_by=auth.user.email,
        )
    except PublicQuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PublicQuoteNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return PublicQuoteCreated(
        quote_number=stored.quote_number,
        issued_at=stored.issued_at,
        valid_until=stored.valid_until,
    )
