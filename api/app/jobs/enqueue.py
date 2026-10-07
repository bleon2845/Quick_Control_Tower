"""Create and enqueue Finance jobs. API process only — never runs the work."""

from __future__ import annotations

from typing import Any

from api.app.jobs.schema import (
    KIND_ANALYSIS,
    KIND_COMMIT_BUDGET,
    KIND_COMMIT_CUSTOMER,
    KIND_COMMIT_NEWCUSTOMER,
    KIND_QB_REFRESH,
    KIND_WAREHOUSE_PALLETS,
    KIND_TO_QUEUE,
    KIND_UPLOAD,
    JobProgress,
    JobRecord,
    lock_group_for,
)
from api.app.jobs.store import (
    JobConflictError,
    QueueUnavailableError,
    get_job_store,
    new_job_id,
    utc_now,
)

_ACTIVE = frozenset({"queued", "running"})


def _active_record(job_id: str | None) -> JobRecord | None:
    if not job_id:
        return None
    record = get_job_store().get(job_id)
    if record is None or record.status not in _ACTIVE:
        return None
    return record


def enqueue_job(
    *,
    kind: str,
    user_id: int,
    params: dict[str, Any],
    message: str,
    upload_kind: str | None = None,
    reuse_same_kind: bool = True,
) -> tuple[JobRecord, bool]:
    store = get_job_store()
    group = lock_group_for(kind, upload_kind=upload_kind)
    existing = _active_record(store.get_lock(user_id, group))
    if existing is not None:
        if reuse_same_kind and existing.kind == kind:
            return existing, True
        raise JobConflictError(
            "Another finance job is already queued or running. Wait for it to finish.",
            existing=existing,
        )

    queue = KIND_TO_QUEUE[kind]
    now = utc_now()
    job_id = new_job_id()
    locked_by = store.acquire_lock(user_id, group, job_id)
    if locked_by:
        raced = _active_record(locked_by)
        if raced is not None:
            if reuse_same_kind and raced.kind == kind:
                return raced, True
            raise JobConflictError(
                "Another finance job is already queued or running. Wait for it to finish.",
                existing=raced,
            )
        store.steal_lock(user_id, group, job_id)

    record = JobRecord(
        id=job_id,
        kind=kind,
        queue=queue,
        user_id=user_id,
        status="queued",
        progress=JobProgress(done=0, total=1, message=message),
        params=params,
        created_at=now,
        updated_at=now,
    )
    store.create(record)
    store.enqueue(queue, job_id)
    return record, False


def enqueue_upload(
    user_id: int,
    *,
    upload_kind: str,
    file_path: str,
    filename: str,
) -> tuple[JobRecord, bool]:
    return enqueue_job(
        kind=KIND_UPLOAD,
        user_id=user_id,
        upload_kind=upload_kind,
        params={"uploadKind": upload_kind, "filePath": file_path, "filename": filename},
        message="File queued",
    )


def enqueue_commit(user_id: int, *, commit: str) -> tuple[JobRecord, bool]:
    kinds = {
        "budget": KIND_COMMIT_BUDGET,
        "customer": KIND_COMMIT_CUSTOMER,
        "newcustomer": KIND_COMMIT_NEWCUSTOMER,
    }
    kind = kinds[commit]
    labels = {
        KIND_COMMIT_BUDGET: "Budget update queued",
        KIND_COMMIT_CUSTOMER: "Customer update queued",
        KIND_COMMIT_NEWCUSTOMER: "New-customer update queued",
    }
    return enqueue_job(kind=kind, user_id=user_id, params={"commit": commit}, message=labels[kind])


def enqueue_analysis(
    user_id: int,
    *,
    year: int,
    month: int,
    period_label: str,
    sync_full_file: bool,
) -> tuple[JobRecord, bool]:
    return enqueue_job(
        kind=KIND_ANALYSIS,
        user_id=user_id,
        params={
            "year": year,
            "month": month,
            "periodLabel": period_label,
            "syncFullFile": sync_full_file,
        },
        message="Analysis queued",
        reuse_same_kind=True,
    )


def enqueue_qb_refresh(user_id: int) -> tuple[JobRecord, bool]:
    return enqueue_job(
        kind=KIND_QB_REFRESH,
        user_id=user_id,
        params={},
        message="QuickBooks analytics refresh queued",
        reuse_same_kind=True,
    )


def enqueue_warehouse_pallets_refresh(
    user_id: int,
    *,
    year: int,
    month: int,
) -> tuple[JobRecord, bool]:
    return enqueue_job(
        kind=KIND_WAREHOUSE_PALLETS,
        user_id=user_id,
        params={"year": year, "month": month},
        message=f"Warehouse PalletSizes refresh queued for {year}-{month:02d}",
        reuse_same_kind=True,
    )


def list_active_jobs(user_id: int) -> list[JobRecord]:
    try:
        jobs = get_job_store().list_user_jobs(user_id)
    except QueueUnavailableError:
        return []
    return [job for job in jobs if job.status in _ACTIVE]


__all__ = [
    "enqueue_analysis",
    "enqueue_commit",
    "enqueue_qb_refresh",
    "enqueue_warehouse_pallets_refresh",
    "enqueue_upload",
    "list_active_jobs",
    "QueueUnavailableError",
    "JobConflictError",
]
