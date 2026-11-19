"""Panel de automatizaciones: solo lectura. Las automatizaciones corren en el scheduler."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import ProgrammingError

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from services.automations.import_documents.queries import fetch_asns, fetch_mails, fetch_summary

router = APIRouter(
    prefix="/automations",
    tags=["automations"],
    dependencies=[Depends(require_page_access("finances"))],
)

_MISSING_TABLES = (
    "Faltan las tablas de la automatización. Aplique scripts/093, 103 y 104 en la base de datos."
)


def _run(query, **kwargs: Any) -> Any:
    from services.database import engine

    try:
        with engine.connect() as conn:
            return query(conn, **kwargs)
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            raise HTTPException(status_code=409, detail=_MISSING_TABLES) from error
        raise


@router.get("/import-documents/summary")
def import_documents_summary(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    days: int = Query(default=30, ge=1, le=365),
) -> dict[str, Any]:
    del auth
    return _run(fetch_summary, days=days)


@router.get("/import-documents/mails")
def import_documents_mails(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    days: int = Query(default=30, ge=1, le=365),
    status: Literal["processed", "needs_review", "failed"] | None = None,
) -> dict[str, Any]:
    del auth
    return {"mails": _run(fetch_mails, days=days, status=status)}


@router.get("/import-documents/asns")
def import_documents_asns(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    days: int = Query(default=30, ge=1, le=365),
    status: Literal["accepted", "needs_review"] | None = None,
    q: str | None = Query(default=None, max_length=80),
) -> dict[str, Any]:
    del auth
    return {"asns": _run(fetch_asns, days=days, status=status, search=q)}
