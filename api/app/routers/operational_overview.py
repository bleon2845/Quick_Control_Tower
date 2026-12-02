"""Operational Overview API routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import ProgrammingError

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from qct.core.db.schema_guard import SchemaMissingError
from services.database import engine
from services.operational_overview_dashboard import build_operational_overview_dashboard
from services.operational_overview_hourly import build_operational_overview_hourly
from services.operational_overview_summary import build_operational_overview_summary
from services.warehouse_schema_requirements import (
    MINTSOFT_ORDERS_NEW,
    require_warehouse_relations,
)

router = APIRouter(
    prefix="/operational-overview",
    tags=["operational-overview"],
    dependencies=[Depends(require_page_access("warehouse"))],
)


def _handle_operational_error(exc: Exception) -> None:
    if isinstance(exc, SchemaMissingError):
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if isinstance(exc, ProgrammingError):
        raise HTTPException(
            status_code=503,
            detail=(
                "La tabla mintsoft_orders_new no está lista. "
                "Aplica las migraciones con scripts/migrate.py --apply."
            ),
        ) from exc
    raise HTTPException(
        status_code=500,
        detail=f"Operational Overview: {exc}",
    ) from exc


@router.get("/summary")
def operational_overview_summary(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    try:
        require_warehouse_relations(engine, MINTSOFT_ORDERS_NEW)
        return build_operational_overview_summary()
    except HTTPException:
        raise
    except Exception as exc:
        _handle_operational_error(exc)


@router.get("/hourly")
def operational_overview_hourly(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    client: Annotated[str | None, Query(description="Client short name filter")] = None,
) -> dict:
    del auth
    try:
        require_warehouse_relations(engine, MINTSOFT_ORDERS_NEW)
        return build_operational_overview_hourly(client=client)
    except HTTPException:
        raise
    except Exception as exc:
        _handle_operational_error(exc)


@router.get("/dashboard")
def operational_overview_dashboard(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    client: Annotated[str | None, Query(description="Client short name filter")] = None,
) -> dict:
    del auth
    try:
        require_warehouse_relations(engine, MINTSOFT_ORDERS_NEW)
        return build_operational_overview_dashboard(client=client)
    except HTTPException:
        raise
    except Exception as exc:
        _handle_operational_error(exc)
