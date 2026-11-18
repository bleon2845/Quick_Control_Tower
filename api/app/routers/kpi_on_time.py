"""Customer KPI On Time justifications — company settings."""

from __future__ import annotations

import logging
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.app.config import get_settings
from api.app.dependencies import AuthContext, require_auth_context, require_company_admin, require_company_user
from api.app.services.kpi.common import KpiFilterParams, enforce_client_for_user
from api.app.services.kpi.inbound_service import build_inbound_table
from api.app.services.kpi.outbound_service import build_outbound_table
from api.app.uploads import read_upload_limited
from services.kpi_on_time import (
    attach_justifications,
    delete_on_time_records,
    parse_on_time_excel,
    patch_on_time_records,
    record_from_manual,
    row_order_number,
    template_excel_bytes,
    upsert_on_time_justification,
    upsert_on_time_records,
)

router = APIRouter(prefix="/kpi/on-time", tags=["kpi-on-time"])
logger = logging.getLogger(__name__)

OnTimeStream = Literal["outbound", "inbound"]


class OnTimeNovedadCreate(BaseModel):
    customer: str = ""
    report_date: date | None = Field(default=None, alias="reportDate")
    resolution_date: date | None = Field(default=None, alias="resolutionDate")
    order_number: str = Field(min_length=1, alias="orderNumber")
    type: str = ""
    responsible: str = ""
    status: str = ""
    comments: str = ""

    model_config = {"populate_by_name": True}


class OnTimeBulkPatch(BaseModel):
    keys: list[str] = Field(min_length=1)
    customer: str | None = None
    report_date: date | None = Field(default=None, alias="reportDate")
    resolution_date: date | None = Field(default=None, alias="resolutionDate")
    type: str | None = None
    responsible: str | None = None
    status: str | None = None
    comments: str | None = None

    model_config = {"populate_by_name": True}


class OnTimeDeleteRequest(BaseModel):
    keys: list[str] = Field(min_length=1)


class OnTimeJustificationWrite(BaseModel):
    order_number: str = Field(min_length=1, alias="orderNumber")
    customer: str = ""
    novedad: str = ""
    responsible: str = ""
    observation: str = ""

    model_config = {"populate_by_name": True}


def _actor(auth: AuthContext) -> str:
    return (auth.user.email or "").strip()


def _filter_params(year: str, month: str, client: str, user) -> KpiFilterParams:
    return KpiFilterParams(
        year=year,
        month=month,
        period="All",
        client=enforce_client_for_user((client or "").strip() or "All", user),
        data_source="postgresql",
    )


@router.get("")
def list_on_time(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    stream: Annotated[OnTimeStream, Query()],
    year: Annotated[str, Query()] = "All",
    month: Annotated[str, Query()] = "All",
    client: Annotated[str, Query()] = "All",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200, alias="pageSize")] = 100,
) -> dict[str, Any]:
    empty = {
        "rows": [],
        "totalRows": 0,
        "page": page,
        "pageSize": page_size,
        "totalPages": 0,
        "stream": stream,
    }
    if year in {"", "All"} or month in {"", "All"} or client in {"", "All"}:
        return empty
    params = _filter_params(year, month, client, auth.user)
    try:
        if stream == "outbound":
            payload = build_outbound_table(
                auth.user, params, table="late_ontime", page=page, page_size=page_size
            )
        else:
            payload = build_inbound_table(
                auth.user, params, table="late_asns", page=page, page_size=page_size
            )
        rows = payload.get("rows") or []
        payload["rows"] = attach_justifications(stream, rows)
        payload["stream"] = stream
        return payload
    except Exception as error:
        logger.exception("Failed to list On Time late orders for stream=%s", stream)
        raise HTTPException(status_code=500, detail="Could not load late orders. Check the API logs.") from error


@router.get("/template")
def download_template(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    stream: Annotated[OnTimeStream, Query()],
) -> Response:
    del auth
    content, filename = template_excel_bytes(stream=stream)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/upload")
async def upload_on_time_excel(
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    stream: Annotated[OnTimeStream, Query()],
    file: UploadFile = File(...),
) -> dict[str, Any]:
    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    try:
        records, errors = parse_on_time_excel(content, stream=stream)
        result = upsert_on_time_records(
            records, stream=stream, source="excel", actor=_actor(auth), reject_existing=True
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {
        **result,
        "skipped": len(errors),
        "errors": errors[:50],
        "rowCount": len(records),
    }


@router.put("/justification")
def save_on_time_justification(
    payload: OnTimeJustificationWrite,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    stream: Annotated[OnTimeStream, Query()],
) -> dict[str, Any]:
    order_number = row_order_number(
        {"orderNumber": payload.order_number, "ORDERNUMBER": payload.order_number, "ID": payload.order_number},
        stream,
    )
    if not order_number:
        raise HTTPException(status_code=400, detail="ORDER is required")
    try:
        result = upsert_on_time_justification(
            stream=stream,
            order_number=order_number,
            customer=payload.customer,
            novedad=payload.novedad,
            responsible=payload.responsible,
            observation=payload.observation,
            actor=_actor(auth),
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {**result, "rowCount": result.get("inserted", 0) + result.get("updated", 0)}


@router.post("")
def create_on_time_manual(
    payload: OnTimeNovedadCreate,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    stream: Annotated[OnTimeStream, Query()],
) -> dict[str, Any]:
    try:
        record = record_from_manual(payload.model_dump(by_alias=True), stream=stream)
        result = upsert_on_time_records([record], stream=stream, source="manual", actor=_actor(auth))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {**result, "rowCount": 1}


@router.patch("/bulk")
def patch_on_time_bulk(
    payload: OnTimeBulkPatch,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    stream: Annotated[OnTimeStream, Query()],
) -> dict[str, Any]:
    patch = payload.model_dump(by_alias=True, exclude_unset=True)
    keys = [str(item).strip() for item in patch.pop("keys", []) if str(item).strip()]
    try:
        result = patch_on_time_records(keys, patch, stream=stream, actor=_actor(auth))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {**result, "rowCount": result["updated"]}


@router.post("/delete")
def delete_on_time_bulk(
    payload: OnTimeDeleteRequest,
    auth: Annotated[AuthContext, Depends(require_company_admin)],
    stream: Annotated[OnTimeStream, Query()],
) -> dict[str, Any]:
    del auth
    keys = [item.strip() for item in payload.keys if item.strip()]
    result = delete_on_time_records(keys, stream=stream)
    return {**result, "rowCount": result["deleted"]}
