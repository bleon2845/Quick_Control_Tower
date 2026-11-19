"""Manual warehouse location catalog for the Storage map."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from services.api.warehouse_locations import WAREHOUSE_ID
from services.etl.sync_warehouse_locations import run_sync
from services.warehouse_location_store import load_location_layout
from services.warehouse_storage_occupancy import load_storage_occupancy

router = APIRouter(
    prefix="/warehouse/locations",
    tags=["warehouse-locations"],
    dependencies=[Depends(require_page_access("warehouse"))],
)


# No trailing slash. Next strips it before proxying, and a slash redirect
# would send the browser to http://api:8000, which it cannot resolve.
@router.get("")
def get_warehouse_locations(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, Any]:
    del auth
    try:
        return load_location_layout(warehouse_id=WAREHOUSE_ID)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Warehouse locations: {exc}") from exc


@router.get("/occupancy")
def get_warehouse_occupancy(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, Any]:
    del auth
    try:
        return load_storage_occupancy(warehouse_id=WAREHOUSE_ID)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Warehouse occupancy: {exc}") from exc


@router.post("/sync")
def sync_warehouse_locations(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, Any]:
    del auth
    try:
        return run_sync(warehouse_id=WAREHOUSE_ID)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Warehouse location sync failed: {exc}") from exc
