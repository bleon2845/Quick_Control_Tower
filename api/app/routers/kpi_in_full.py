"""Customer KPI IN FULL novedades — company settings."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.app.config import get_settings
from api.app.dependencies import AuthContext, require_auth_context, require_company_admin, require_company_user
from api.app.services.kpi.common import enforce_client_for_user
from api.app.uploads import read_upload_limited
from services.kpi_in_full import (
    delete_in_full_records,
    list_in_full_novedades,
    parse_in_full_excel,
    patch_in_full_records,
    record_from_manual,
    template_excel_bytes,
    upsert_in_full_records,
)

router = APIRouter(prefix="/kpi/in-full", tags=["kpi-in-full"])


class InFullNovedadCreate(BaseModel):
    customer: str = ""
    report_date: date | None = Field(default=None, alias="reportDate")
    order_date: date | None = Field(default=None, alias="orderDate")
    resolution_date: date | None = Field(default=None, alias="resolutionDate")
    order_number: str = Field(min_length=1, alias="orderNumber")
    type: str = ""
    responsible: str = ""
    sku: str = Field(min_length=1)
    qty: float | None = None
    cost: float | None = None
    status: str = ""
    comments: str = ""

    model_config = {"populate_by_name": True}


class InFullKey(BaseModel):
    order_number: str = Field(min_length=1, alias="orderNumber")
    sku: str = Field(min_length=1)

    model_config = {"populate_by_name": True}


class InFullBulkPatch(BaseModel):
    keys: list[InFullKey] = Field(min_length=1)
    customer: str | None = None
    report_date: date | None = Field(default=None, alias="reportDate")
    order_date: date | None = Field(default=None, alias="orderDate")
    resolution_date: date | None = Field(default=None, alias="resolutionDate")
    type: str | None = None
    responsible: str | None = None
    qty: float | None = None
    cost: float | None = None
    status: str | None = None
    comments: str | None = None

    model_config = {"populate_by_name": True}


class InFullDeleteRequest(BaseModel):
    keys: list[InFullKey] = Field(min_length=1)

    model_config = {"populate_by_name": True}


def _actor(auth: AuthContext) -> str:
    return (auth.user.email or "").strip()


@router.get("")
def list_in_full(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
    limit: Annotated[int, Query(ge=1, le=2000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
    q: Annotated[str, Query()] = "",
    customer: Annotated[str, Query()] = "",
    year: Annotated[str, Query()] = "",
    month: Annotated[str, Query()] = "",
) -> dict[str, Any]:
    scoped = enforce_client_for_user((customer or "").strip() or "All", auth.user)
    return list_in_full_novedades(
        limit=limit, offset=offset, q=q, customer=scoped, year=year, month=month
    )


@router.get("/template")
def download_template(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> Response:
    del auth
    content, filename = template_excel_bytes()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/upload")
async def upload_in_full_excel(
    request: Request,
    auth: Annotated[AuthContext, Depends(require_company_user)],
    file: UploadFile = File(...),
) -> dict[str, Any]:
    content = await read_upload_limited(
        file,
        max_bytes=get_settings().max_upload_bytes,
        request=request,
    )
    try:
        records, errors = parse_in_full_excel(content)
        result = upsert_in_full_records(
            records, source="excel", actor=_actor(auth), reject_existing=True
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
def create_in_full_manual(
    payload: InFullNovedadCreate,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, Any]:
    try:
        record = record_from_manual(payload.model_dump(by_alias=True))
        result = upsert_in_full_records([record], source="manual", actor=_actor(auth))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {**result, "rowCount": 1}


@router.patch("/bulk")
def patch_in_full_bulk(
    payload: InFullBulkPatch,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, Any]:
    patch = payload.model_dump(by_alias=True, exclude_unset=True)
    keys_raw = patch.pop("keys", [])
    keys = [
        (str(item["orderNumber"]).strip(), str(item["sku"]).strip())
        for item in keys_raw
        if str(item.get("orderNumber") or "").strip() and str(item.get("sku") or "").strip()
    ]
    try:
        result = patch_in_full_records(keys, patch, actor=_actor(auth))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {**result, "rowCount": result["updated"]}


@router.post("/delete")
def delete_in_full_bulk(
    payload: InFullDeleteRequest,
    auth: Annotated[AuthContext, Depends(require_company_admin)],
) -> dict[str, Any]:
    del auth
    keys = [
        (item.order_number.strip(), item.sku.strip())
        for item in payload.keys
        if item.order_number.strip() and item.sku.strip()
    ]
    result = delete_in_full_records(keys)
    return {**result, "rowCount": result["deleted"]}
