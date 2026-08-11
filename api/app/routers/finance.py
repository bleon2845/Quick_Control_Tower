"""Finance API routes — Financial Analysis dashboard."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from api.app.config import get_settings
from api.app.dependencies import AuthContext, require_company_user
from api.app.uploads import read_upload_limited
from api.app.services.finance.analysis_service import (
    FinanceAnalysisPipelineError,
    analysis_inputs_ready,
    diagnose_budget_compliance_numeric_issues,
    run_finance_analysis_pipeline,
)
from api.app.services.finance.charts_service import build_finance_charts
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.meta_service import build_finance_meta
from api.app.services.finance.response_cache import invalidate_finance_response_cache
from api.app.services.finance.snapshot_service import read_finance_snapshot_stream
from api.app.services.finance.summary_service import build_finance_summary
from api.app.services.finance.tables_service import TableKey, build_finance_table, build_finance_tables_meta
from api.app.services.finance.upload_service import (
    TemplateKind,
    UploadKind,
    build_uploads_status,
    commit_budget_update,
    commit_customer_update,
    commit_newcustomer_update,
    get_template_bytes,
    refresh_qb_analytics_from_scratch,
    upload_finance_file,
)
from api.app.services.kpi.observability import record_latency_ms

router = APIRouter(prefix="/finance", tags=["finance"])


def _filter_params(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    businessLine: str = Query("All"),
    bdm: str = Query("All"),
    customer: str = Query("All"),
) -> FinanceFilterParams:
    return FinanceFilterParams(
        year=year,
        month=month,
        business_line=businessLine,
        bdm=bdm,
        customer=customer,
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


class FinanceAnalysisRequest(BaseModel):
    year: int = Field(..., ge=2000, le=2100)
    month: int = Field(..., ge=1, le=12)
    periodLabel: str = ""
    syncFullFile: bool = False


@router.post("/cache/invalidate")
def invalidate_finance_cache(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, bool]:
    del auth
    invalidate_finance_response_cache()
    return {"ok": True}


@router.get("/meta")
def finance_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    return build_finance_meta()


@router.get("/summary")
def finance_summary(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_finance_summary(params)


@router.get("/charts")
def finance_charts(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_finance_charts(params)


@router.get("/tables/meta")
def finance_tables_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_finance_tables_meta(params)


@router.get("/tables")
def finance_tables(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
    table: TableKey = Query("quotes"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
) -> dict:
    del auth
    return build_finance_table(params, table=table, page=page, page_size=page_size)


@router.get("/uploads/status")
def finance_uploads_status(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    return build_uploads_status(auth.user.id)


@router.post("/uploads/{kind}")
async def finance_upload_file(
    kind: UploadKind,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    file: UploadFile = File(...),
) -> dict:
    from fastapi import HTTPException

    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    try:
        return upload_finance_file(
            auth.user.id,
            kind,
            file_bytes=content,
            filename=file.filename or "",
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ImportError as error:
        raise HTTPException(
            status_code=503,
            detail="Missing Python dependency for Excel uploads. Run: pip install -r api/requirements.txt",
        ) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.post("/uploads/budget/commit")
def finance_commit_budget(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    try:
        return commit_budget_update(auth.user.id)
    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/uploads/customer/commit")
def finance_commit_customer(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    try:
        return commit_customer_update(auth.user.id)
    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/uploads/newcustomer/commit")
def finance_commit_newcustomer(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    try:
        return commit_newcustomer_update(auth.user.id)
    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/uploads/analytics/refresh")
def finance_refresh_qb_analytics(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    invalidate_finance_response_cache()
    return refresh_qb_analytics_from_scratch()


@router.get("/templates/{kind}")
def finance_template_download(
    kind: TemplateKind,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> Response:
    del auth
    content, filename = get_template_bytes(kind)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/analysis/status")
def finance_analysis_status(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    status = build_uploads_status(auth.user.id)
    return {
        "inputsReady": analysis_inputs_ready(auth.user.id),
        **status,
    }


@router.get("/analysis/diagnostics")
def finance_analysis_diagnostics(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    year: Annotated[int, Query(ge=2000, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
) -> dict:
    del auth
    return diagnose_budget_compliance_numeric_issues(year=year, month=month)


@router.post("/analysis/run")
def finance_run_analysis(
    body: FinanceAnalysisRequest,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    period_label = body.periodLabel or f"{body.month}/{body.year}"
    try:
        return run_finance_analysis_pipeline(
            auth.user.id,
            year=body.year,
            month=body.month,
            period_label=period_label,
            sync_full_file=body.syncFullFile,
        )
    except FinanceAnalysisPipelineError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail=error.to_dict()) from error
    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        import logging

        logging.getLogger(__name__).exception("finance analysis/run failed")
        from fastapi import HTTPException

        raise HTTPException(
            status_code=500,
            detail=f"Finance analysis failed: {error}",
        ) from error


@router.get("/stream")
async def finance_stream(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    del auth

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()

        t0 = time.perf_counter()
        summary = build_finance_summary(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="summary")
        yield _sse_event("summary", summary)
        if summary.get("empty") and not summary.get("ytdBlCards"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        t0 = time.perf_counter()
        charts = build_finance_charts(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables_meta = build_finance_tables_meta(params)
        record_latency_ms((time.perf_counter() - t0) * 1000, section="tables_meta")
        yield _sse_event("tables_meta", tables_meta)
        yield _sse_event("done", {"ok": True})
        record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/snapshot/meta")
def finance_snapshot_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    return build_finance_meta()


@router.get("/snapshot/stream")
async def finance_snapshot_stream(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    del auth

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()
        cached = read_finance_snapshot_stream(params)

        t0 = time.perf_counter()
        summary = cached.get("summary") or build_finance_summary(params)
        if cached.get("summary"):
            summary = {**summary, "snapshot": True}
        record_latency_ms((time.perf_counter() - t0) * 1000, section="summary")
        yield _sse_event("summary", summary)
        if summary.get("empty") and not summary.get("ytdBlCards"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        t0 = time.perf_counter()
        charts = cached.get("charts") or build_finance_charts(params)
        if cached.get("charts"):
            charts = {**charts, "snapshot": True}
        record_latency_ms((time.perf_counter() - t0) * 1000, section="charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables_meta = cached.get("tables_meta") or build_finance_tables_meta(params)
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
