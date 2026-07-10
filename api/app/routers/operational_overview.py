"""Operational Overview API routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import ProgrammingError

from api.app.dependencies import AuthContext, require_company_user
from services.etl.schema_bootstrap import ensure_mintsoft_orders_new_schema
from services.database import engine
from services.operational_overview_dashboard import build_operational_overview_dashboard
from services.operational_overview_summary import build_operational_overview_summary

router = APIRouter(prefix="/operational-overview", tags=["operational-overview"])


@router.get("/summary")
def operational_overview_summary(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    try:
        ensure_mintsoft_orders_new_schema(engine)
        return build_operational_overview_summary()
    except ProgrammingError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "La tabla mintsoft_orders_new no está lista. "
                "Ejecute: python -m services.etl.sync_mintsoft_orders_new"
            ),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Operational Overview: {exc}",
        ) from exc


@router.get("/dashboard")
def operational_overview_dashboard(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    try:
        ensure_mintsoft_orders_new_schema(engine)
        return build_operational_overview_dashboard()
    except ProgrammingError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "La tabla mintsoft_orders_new no está lista. "
                "Ejecute: python -m services.etl.sync_mintsoft_orders_new"
            ),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Operational Overview: {exc}",
        ) from exc
