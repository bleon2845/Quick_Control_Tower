"""Finance API routes — Financial Analysis dashboard."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from functools import partial
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from api.app.config import get_settings
from api.app.dependencies import AuthContext, require_company_user, require_page_access
from api.app.jobs.enqueue import (
    JobConflictError,
    QueueUnavailableError,
    enqueue_analysis,
    enqueue_commit,
    enqueue_qb_refresh,
    enqueue_upload,
    enqueue_warehouse_pallets_refresh,
)
from api.app.jobs.files import delete_upload, save_upload_bytes
from api.app.jobs.schema import JobRecord
from api.app.uploads import read_upload_limited
from api.app.services.finance.analysis_service import (
    analysis_inputs_ready,
    diagnose_budget_compliance_numeric_issues,
)
from api.app.services.finance.charts_service import build_finance_charts, build_finance_quotes_panel
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.meta_service import build_finance_meta
from api.app.services.finance.response_cache import invalidate_finance_response_cache
from api.app.services.finance.snapshot_service import (
    finance_params_for_period,
    read_finance_snapshot_stream,
)
from api.app.services.finance.summary_service import build_finance_summary
from api.app.services.finance.tables_service import TableKey, build_finance_table, build_finance_tables_meta
from api.app.services.finance.upload_service import (
    TemplateKind,
    UploadKind,
    build_uploads_status,
    clear_system_uploads,
    get_template_bytes,
)
from services.finance_closed_month import close_finance_month
from api.app.services.kpi.observability import record_latency_ms

router = APIRouter(
    prefix="/finance",
    tags=["finance"],
    dependencies=[Depends(require_page_access("finances"))],
)
logger = logging.getLogger("qct.finance.api")


def _accepted_job(record: JobRecord, *, reused: bool = False) -> JSONResponse:
    return JSONResponse(status_code=202, content=record.to_public_dict(reused=reused))


def _raise_job_error(error: Exception) -> None:
    if isinstance(error, QueueUnavailableError):
        raise HTTPException(
            status_code=503,
            detail="Job queue is unavailable. Start Redis and the finance worker.",
        ) from error
    if isinstance(error, JobConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    raise error


def _filter_params(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    businessLine: str = Query("All"),
    bdm: str = Query("All"),
    customer: str = Query("All"),
    warehouseClient: str = Query("All"),
) -> FinanceFilterParams:
    return FinanceFilterParams(
        year=year,
        month=month,
        business_line=businessLine,
        bdm=bdm,
        customer=customer,
        warehouse_client=warehouseClient,
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


async def _finance_section(section: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run CPU/DB-bound finance builders off the event loop so /health stays responsive."""
    t0 = time.perf_counter()
    result = await run_in_threadpool(partial(fn, *args, **kwargs))
    record_latency_ms((time.perf_counter() - t0) * 1000, section=section)
    return result


class FinanceAnalysisRequest(BaseModel):
    year: int = Field(..., ge=2000, le=2100)
    month: int = Field(..., ge=1, le=12)
    periodLabel: str = ""
    syncFullFile: bool = False


class FinanceCloseMonthRequest(BaseModel):
    year: int = Field(..., ge=2000, le=2100)
    month: int = Field(..., ge=1, le=12)


class FinanceCustomerCatalogWrite(BaseModel):
    nameCustomer: str
    bdm: str
    assignedBdm: str
    customerProfile: str
    industry: str
    originCountry: str
    customerLanguage: str
    region: str
    originalNameCustomer: str | None = None


@router.post("/cache/invalidate")
def invalidate_finance_cache(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, bool]:
    del auth
    invalidate_finance_response_cache()
    return {"ok": True}


def _customer_catalog_http_error(error: Exception) -> None:
    from services.finance_customer_catalog import CustomerCatalogError

    if isinstance(error, CustomerCatalogError):
        message = str(error)
        status_code = 404 if "not found" in message.lower() else 409 if "already exists" in message.lower() else 400
        raise HTTPException(status_code=status_code, detail=message) from error
    raise error


@router.get("/catalog/customers")
def finance_customer_catalog_list(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    customer: str = Query(""),
    bdm: str = Query(""),
    assignedBdm: str = Query(""),
) -> dict:
    del auth
    from services.finance_customer_catalog import list_customer_catalog

    return list_customer_catalog(customer=customer, bdm=bdm, assigned_bdm=assignedBdm)


@router.post("/catalog/customers")
def finance_customer_catalog_create(
    body: FinanceCustomerCatalogWrite,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    from services.finance_customer_catalog import create_customer_catalog_row

    try:
        row = create_customer_catalog_row(body.model_dump(), actor=auth.user.email)
    except Exception as error:
        _customer_catalog_http_error(error)
        raise
    invalidate_finance_response_cache()
    return {"ok": True, "row": row}


@router.put("/catalog/customers")
def finance_customer_catalog_update(
    body: FinanceCustomerCatalogWrite,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    from services.finance_customer_catalog import update_customer_catalog_row

    original = (body.originalNameCustomer or "").strip()
    try:
        row = update_customer_catalog_row(
            original,
            body.model_dump(),
            actor=auth.user.email,
        )
    except Exception as error:
        _customer_catalog_http_error(error)
        raise
    invalidate_finance_response_cache()
    return {"ok": True, "row": row}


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


@router.get("/quotes-panel")
def finance_quotes_panel(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_finance_quotes_panel(params)


@router.get("/charts")
def finance_charts(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    return build_finance_charts(params)


@router.get("/general-tariff")
def finance_general_tariff(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    year: Annotated[int, Query(ge=2000, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
    client: Annotated[str | None, Query()] = None,
) -> dict:
    """Summary del tarifario general, con una semana de lunes a domingo."""
    del auth
    from services.database import engine
    from services.finance_general_tariff import build_summary, default_taxes_path
    from sqlalchemy.exc import ProgrammingError

    try:
        with engine.connect() as conn:
            payload = build_summary(
                conn,
                year=year,
                month=month,
                client=client,
                seed_path=default_taxes_path(),
            )
            conn.commit()
            return payload
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(
                status_code=409,
                detail="Falta la tabla del tarifario general. Aplique scripts/105_finance_general_tariff.sql.",
            ) from error
        raise


@router.get("/general-tariff/template")
def finance_general_tariff_template(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    client: Annotated[str, Query()],
) -> Response:
    """Plantilla del cliente con sus últimas tarifas, o el ejemplo si aún no cargó."""
    del auth
    from services.database import engine
    from services.finance_general_tariff import (
        TariffFileError,
        canonical_client,
        default_taxes_path,
        render_tariff_csv,
        tariff_rows_for_template,
    )
    from sqlalchemy.exc import ProgrammingError

    try:
        chosen = canonical_client(client)
    except TariffFileError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    try:
        with engine.connect() as conn:
            rows = tariff_rows_for_template(conn, chosen, default_taxes_path())
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(
                status_code=409,
                detail="Falta la tabla del tarifario general. Aplique scripts/105_finance_general_tariff.sql.",
            ) from error
        raise
    filename = f"tarifario_{chosen.lower()}.csv"
    return Response(
        content=render_tariff_csv(rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/general-tariff")
async def finance_upload_general_tariff(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    request: Request,
    file: Annotated[UploadFile, File()],
    client: Annotated[str, Form()],
) -> dict:
    """Reemplaza las tarifas de un cliente con un archivo xlsx o csv."""
    del auth
    from services.database import engine
    from services.finance_general_tariff import TariffFileError, parse_tariff_file, replace_tariff
    from sqlalchemy.exc import ProgrammingError

    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    filename = file.filename or "tarifario.xlsx"
    try:
        rows = parse_tariff_file(content, filename)
        with engine.begin() as conn:
            count = replace_tariff(conn, client, rows)
    except TariffFileError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(
                status_code=409,
                detail="Falta la tabla del tarifario general. Aplique scripts/105 y 106.",
            ) from error
        raise
    return {"rows": count, "client": client.strip()}


@router.get("/inbound-asns")
def finance_inbound_asns(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    year: Annotated[int, Query(ge=2000, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
    client: Annotated[str | None, Query()] = None,
) -> dict:
    """ASN de Mintsoft del mes filtrado, unidos a las cajas y el contenedor del BL."""
    del auth
    from services.automations.import_documents.queries import fetch_inbound_asn_billing
    from services.database import engine
    from sqlalchemy.exc import ProgrammingError

    try:
        with engine.connect() as conn:
            return fetch_inbound_asn_billing(conn, year=year, month=month, client=client)
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Faltan las tablas de documentos de importación. "
                    "Aplique scripts/093, 103 y 104."
                ),
            ) from error
        raise


@router.get("/outbound-orders")
def finance_outbound_orders(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    year: Annotated[int, Query(ge=2000, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
    client: Annotated[str | None, Query()] = None,
) -> dict:
    """Órdenes B2C de Landers despachadas en el mes. Su estado es Invoiced."""
    del auth
    from services.database import engine
    from services.finance_fulfillment import fulfillment_visible_for_client, load_fulfillment_orders
    from sqlalchemy.exc import ProgrammingError

    if not fulfillment_visible_for_client(client):
        return {"orders": []}
    try:
        with engine.connect() as conn:
            return {"orders": load_fulfillment_orders(conn, year=year, month=month)["orders"]}
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(
                status_code=409,
                detail="Falta la tabla de órdenes de Mintsoft. Aplique scripts/016_mintsoft_orders_list.sql.",
            ) from error
        raise


@router.get("/inbound-claude-log")
def finance_inbound_claude_log(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    """Log de tokens y facturación de Claude para los documentos de importación."""
    del auth
    from services.automations.import_documents.queries import fetch_claude_billing_log
    from services.database import engine
    from sqlalchemy.exc import ProgrammingError

    try:
        with engine.connect() as conn:
            return fetch_claude_billing_log(conn)
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Faltan las tablas de documentos de importación. "
                    "Aplique scripts/093, 103 y 104."
                ),
            ) from error
        raise


@router.get("/warehouse-billing")
def finance_warehouse_billing(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> dict:
    del auth
    from services.finance_warehouse_billing import build_warehouse_billing_payload

    return build_warehouse_billing_payload(
        params.year,
        params.month,
        business_line=params.business_line,
        warehouse_client=params.warehouse_client,
    )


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


@router.post("/uploads/clear-system-files")
def finance_clear_system_uploads(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    return clear_system_uploads(auth.user.id)


@router.post("/uploads/{kind}")
async def finance_upload_file(
    kind: UploadKind,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    file: UploadFile = File(...),
) -> JSONResponse:
    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    filename = file.filename or "upload.bin"
    path = save_upload_bytes(uuid4().hex, filename, content)
    try:
        record, reused = enqueue_upload(
            auth.user.id,
            upload_kind=kind,
            file_path=str(path),
            filename=filename,
        )
    except Exception as error:
        delete_upload(path)
        _raise_job_error(error)
        raise
    if reused:
        delete_upload(path)
    return _accepted_job(record, reused=reused)


@router.post("/uploads/budget/commit")
def finance_commit_budget(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> JSONResponse:
    try:
        record, reused = enqueue_commit(auth.user.id, commit="budget")
    except Exception as error:
        _raise_job_error(error)
        raise
    return _accepted_job(record, reused=reused)


@router.post("/uploads/customer/commit")
def finance_commit_customer(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> JSONResponse:
    try:
        record, reused = enqueue_commit(auth.user.id, commit="customer")
    except Exception as error:
        _raise_job_error(error)
        raise
    return _accepted_job(record, reused=reused)


@router.post("/uploads/newcustomer/commit")
def finance_commit_newcustomer(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> JSONResponse:
    try:
        record, reused = enqueue_commit(auth.user.id, commit="newcustomer")
    except Exception as error:
        _raise_job_error(error)
        raise
    return _accepted_job(record, reused=reused)


@router.post("/uploads/analytics/refresh")
def finance_refresh_qb_analytics(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> JSONResponse:
    try:
        record, reused = enqueue_qb_refresh(auth.user.id)
    except Exception as error:
        _raise_job_error(error)
        raise
    return _accepted_job(record, reused=reused)


class FinanceWarehousePalletsRequest(BaseModel):
    year: int = Field(..., ge=2000, le=2100)
    month: int = Field(..., ge=1, le=12)


@router.post("/uploads/warehouse-pallets/refresh")
def finance_refresh_warehouse_pallets(
    body: FinanceWarehousePalletsRequest,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> JSONResponse:
    try:
        record, reused = enqueue_warehouse_pallets_refresh(
            auth.user.id,
            year=body.year,
            month=body.month,
        )
    except Exception as error:
        _raise_job_error(error)
        raise
    return _accepted_job(record, reused=reused)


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
) -> JSONResponse:
    period_label = body.periodLabel or f"{body.month}/{body.year}"
    try:
        record, reused = enqueue_analysis(
            auth.user.id,
            year=body.year,
            month=body.month,
            period_label=period_label,
            sync_full_file=body.syncFullFile,
        )
    except Exception as error:
        _raise_job_error(error)
        raise
    return _accepted_job(record, reused=reused)


@router.post("/close-month")
def finance_close_month(
    body: FinanceCloseMonthRequest,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    closed = close_finance_month(
        body.year,
        body.month,
        closed_by=auth.user.email,
    )
    try:
        from api.app.services.finance.snapshot_service import finance_response_snapshot_key
        from api.app.services.snapshot.store import delete_module_snapshots

        delete_module_snapshots(
            "finance",
            snapshot_key=finance_response_snapshot_key(
                finance_params_for_period(body.year, body.month)
            ),
        )
    except Exception:
        logger.exception("Failed deleting finance snapshot after close-month")
    invalidate_finance_response_cache()
    return {"ok": True, **closed}


@router.get("/stream")
async def finance_stream(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    params: Annotated[FinanceFilterParams, Depends(_filter_params)],
) -> StreamingResponse:
    del auth

    async def event_generator() -> AsyncIterator[str]:
        stream_start = time.perf_counter()

        summary = await _finance_section("summary", build_finance_summary, params)
        yield _sse_event("summary", summary)
        if summary.get("empty") and not summary.get("ytdBlCards"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        charts = await _finance_section("charts", build_finance_charts, params)
        yield _sse_event("charts", charts)

        tables_meta = await _finance_section("tables_meta", build_finance_tables_meta, params)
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
        cached = await run_in_threadpool(partial(read_finance_snapshot_stream, params))

        t0 = time.perf_counter()
        summary = cached.get("summary") or await _finance_section(
            "summary", build_finance_summary, params
        )
        if cached.get("summary"):
            summary = {**summary, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="summary")
        yield _sse_event("summary", summary)
        if summary.get("empty") and not summary.get("ytdBlCards"):
            yield _sse_event("done", {"ok": True})
            record_latency_ms((time.perf_counter() - stream_start) * 1000, section="stream")
            return

        t0 = time.perf_counter()
        charts = cached.get("charts") or await _finance_section(
            "charts", build_finance_charts, params
        )
        if cached.get("charts"):
            charts = {**charts, "snapshot": True}
            record_latency_ms((time.perf_counter() - t0) * 1000, section="charts")
        yield _sse_event("charts", charts)

        t0 = time.perf_counter()
        tables_meta = cached.get("tables_meta") or await _finance_section(
            "tables_meta", build_finance_tables_meta, params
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
