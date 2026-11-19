"""Job status API — poll background Finance work."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from api.app.jobs.enqueue import list_active_jobs
from api.app.jobs.store import QueueUnavailableError, get_job_store

router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
    dependencies=[Depends(require_page_access("finances"))],
)


@router.get("")
@router.get("/")
def list_jobs(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    active: bool = Query(True),
) -> dict:
    del active
    jobs = list_active_jobs(auth.user.id)
    return {"jobs": [job.to_public_dict() for job in jobs]}


@router.get("/{job_id}")
def get_job(
    job_id: str,
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    try:
        record = get_job_store().get(job_id)
    except QueueUnavailableError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job queue is unavailable. Start Redis and the worker process.",
        ) from error
    if record is None or record.user_id != auth.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return record.to_public_dict()
