"""Customer KPI On Time justifications — company settings."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.app.config import get_settings
from api.app.dependencies import AuthContext, require_auth_context, require_company_admin, require_company_user
from api.app.services.kpi.common import enforce_client_for_user
from api.app.uploads import read_upload_limited
from services.kpi_on_time import (
    delete_on_time_records,
    list_on_time_novedades,
    parse_on_time_excel,
    patch_on_time_records,
    record_from_manual,
    template_excel_bytes,
    upsert_on_time_records,
)

router = APIRouter(prefix="/kpi/on-time", tags=["kpi-on-time"])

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


def _actor(auth: AuthContext) -> str:
    return (auth.user.email or "").strip()


@router.get("")
def list_on_time(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    stream: Annotated[OnTimeStream, Query()],
    limit: Annotated[int, Query(ge=1, le=2000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
    q: Annotated[str, Query()] = "",
    customer: Annotated[str, Query()] = "",
) -> dict[str, Any]:
    scoped = enforce_client_for_user((customer or "").strip() or "All", auth.user)
    return list_on_time_novedades(stream=stream, limit=limit, offset=offset, q=q, customer=scoped)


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
