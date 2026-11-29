"""Rates EasyPost API routes."""

from __future__ import annotations

import asyncio
import io
import json
from collections.abc import AsyncIterator, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse

from api.app.config import get_settings
from api.app.dependencies import AuthContext, require_company_user, require_page_access
from api.app.uploads import read_upload_limited
from api.app.services.rates.meta_service import build_rates_meta
from api.app.services.rates.quote_service import (
    export_run_quotes,
    normalize_carrier_filter,
    quote_immediate_from_bytes,
    run_weekly_quotes,
    validate_fedex,
)
from api.app.services.rates.upload_service import (
    get_template_bytes,
    preview_rates_file,
)
from qct.modules.rates.api import progress_payload
from services.easypost_rates_service import read_rates_file, replace_master_rates

router = APIRouter(
    prefix="/rates",
    tags=["rates"],
    dependencies=[Depends(require_page_access("rates"))],
)

ProgressCallback = Callable[[int, int], None]


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


async def _run_with_sse(
    worker: Callable[[ProgressCallback], dict[str, Any]],
    *,
    progress_message: str | None = None,
) -> AsyncIterator[str]:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[tuple[str, dict]] = asyncio.Queue()

    def progress(done: int, total: int) -> None:
        message = progress_message if progress_message and done == 0 and total > 0 else None
        payload = progress_payload(done, total, message)
        loop.call_soon_threadsafe(queue.put_nowait, ("progress", payload))

    def thread_target() -> None:
        try:
            result = worker(progress)
            loop.call_soon_threadsafe(queue.put_nowait, ("complete", result))
        except Exception as exc:
            loop.call_soon_threadsafe(queue.put_nowait, ("error", {"message": str(exc)}))

    thread_future = asyncio.create_task(asyncio.to_thread(thread_target))
    try:
        while True:
            event, payload = await queue.get()
            yield _sse_event(event, payload)
            if event in ("complete", "error"):
                break
    finally:
        await thread_future


@router.get("/meta")
def rates_meta(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    return build_rates_meta()


@router.get("/template")
def rates_template(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> Response:
    del auth
    content, filename = get_template_bytes()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/master/preview")
async def rates_master_preview(
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    file: UploadFile = File(...),
) -> dict:
    del auth
    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    try:
        return preview_rates_file(content, filename=file.filename or "")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/master")
async def rates_replace_master(
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    file: UploadFile = File(...),
) -> StreamingResponse:
    del auth
    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    filename = file.filename or ""

    def worker(progress):
        file_obj = io.BytesIO(content)
        file_obj.name = filename
        df = read_rates_file(file_obj)
        rows = replace_master_rates(df, progress=progress)
        return {"rows": rows, "rowCount": rows}

    return StreamingResponse(
        _run_with_sse(
            worker,
            progress_message="Preparando base de datos (desvincular cotizaciones y borrar maestra)…",
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/quote/immediate")
async def rates_quote_immediate(
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    file: UploadFile = File(...),
    carrierFilter: str = Form("Todos"),
) -> StreamingResponse:
    del auth
    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    filename = file.filename or ""

    try:
        carrier = normalize_carrier_filter(carrierFilter)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    def worker(progress):
        return quote_immediate_from_bytes(
            content,
            filename=filename,
            carrier_filter=carrier,
            progress=progress,
        )

    return StreamingResponse(
        _run_with_sse(worker),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/quote/weekly")
async def rates_quote_weekly(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    carrierFilter: str = Query("FedEx"),
) -> StreamingResponse:
    del auth
    try:
        carrier = normalize_carrier_filter(carrierFilter)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    def worker(progress):
        return run_weekly_quotes(carrier_filter=carrier, progress=progress)

    return StreamingResponse(
        _run_with_sse(worker),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/validate/fedex")
def rates_validate_fedex(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    try:
        return validate_fedex()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.get("/runs/{run_id}/export")
def rates_export_run(
    run_id: int,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> Response:
    del auth
    try:
        content, filename = export_run_quotes(run_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
