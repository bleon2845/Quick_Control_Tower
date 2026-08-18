"""Run a single queued job to completion."""

from __future__ import annotations

import logging

from api.app.jobs.files import delete_upload
from api.app.jobs.schema import KIND_UPLOAD, lock_group_for
from api.app.jobs.store import get_job_store, mark_status
from api.app.jobs.tasks import dispatch, public_job_error

logger = logging.getLogger("qct.jobs")


def process_job(job_id: str) -> None:
    store = get_job_store()
    record = store.get(job_id)
    if record is None:
        logger.warning("Skipping missing job %s", job_id)
        return
    if record.status not in {"queued", "running"}:
        logger.info("Skipping job %s in status %s", job_id, record.status)
        return

    upload_kind = str(record.params.get("uploadKind") or "") if record.kind == KIND_UPLOAD else None
    group = lock_group_for(record.kind, upload_kind=upload_kind)
    mark_status(job_id, "running")
    logger.info("Job %s started (%s user=%s)", job_id, record.kind, record.user_id)
    try:
        result = dispatch(record.kind, job_id, record.user_id, record.params)
        mark_status(job_id, "succeeded", result=result)
        logger.info("Job %s succeeded (%s)", job_id, record.kind)
    except Exception as exc:
        logger.exception("Job %s failed (%s)", job_id, record.kind)
        mark_status(job_id, "failed", error=public_job_error(exc))
        if record.kind == KIND_UPLOAD:
            delete_upload(record.params.get("filePath"))
    finally:
        store.release_lock(record.user_id, group, job_id)
