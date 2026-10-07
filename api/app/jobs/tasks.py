"""Finance work executed by the background worker."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from api.app.jobs.files import delete_upload
from api.app.jobs.schema import (
    KIND_ANALYSIS,
    KIND_COMMIT_BUDGET,
    KIND_COMMIT_CUSTOMER,
    KIND_COMMIT_NEWCUSTOMER,
    KIND_QB_REFRESH,
    KIND_WAREHOUSE_PALLETS,
    KIND_UPLOAD,
    JobProgress,
    pipeline_progress,
)
from api.app.jobs.store import update_progress
from api.app.services.finance.analysis_errors import FinanceAnalysisPipelineError
from api.app.services.finance.analysis_service import run_finance_analysis_pipeline
from api.app.services.finance.upload_service import (
    commit_budget_update,
    commit_customer_update,
    commit_newcustomer_update,
    refresh_qb_analytics_from_scratch,
    refresh_warehouse_asn_pallets,
    upload_finance_file,
)


def _set_message(job_id: str, message: str, *, done: int = 0, total: int = 1) -> None:
    update_progress(job_id, JobProgress(done=done, total=total, message=message))


def run_upload_task(job_id: str, user_id: int, params: dict[str, Any]) -> dict[str, Any]:
    file_path = str(params.get("filePath") or "")
    filename = str(params.get("filename") or "")
    upload_kind = str(params.get("uploadKind") or "")
    _set_message(job_id, "Reading file…")
    content = Path(file_path).read_bytes()
    _set_message(job_id, "Parsing file…")
    try:
        result = upload_finance_file(
            user_id,
            upload_kind,  # type: ignore[arg-type]
            file_bytes=content,
            filename=filename,
        )
    finally:
        delete_upload(file_path)
    return result


def run_commit_task(job_id: str, user_id: int, kind: str) -> dict[str, Any]:
    if kind == KIND_COMMIT_BUDGET:
        _set_message(job_id, "Updating budget database…")
        return commit_budget_update(user_id)
    if kind == KIND_COMMIT_CUSTOMER:
        _set_message(job_id, "Updating customer database…")
        return commit_customer_update(user_id)
    if kind == KIND_COMMIT_NEWCUSTOMER:
        _set_message(job_id, "Updating new-customer database…")
        return commit_newcustomer_update(user_id)
    raise ValueError(f"Unknown commit kind: {kind}")


def run_analysis_task(job_id: str, user_id: int, params: dict[str, Any]) -> dict[str, Any]:
    def on_progress(payload: dict[str, Any]) -> None:
        update_progress(job_id, pipeline_progress(payload))

    _set_message(job_id, "Starting analysis…")
    return run_finance_analysis_pipeline(
        user_id,
        year=int(params["year"]),
        month=int(params["month"]),
        period_label=str(params.get("periodLabel") or ""),
        sync_full_file=bool(params.get("syncFullFile")),
        on_progress=on_progress,
    )


def run_qb_refresh_task(job_id: str, user_id: int) -> dict[str, Any]:
    _set_message(job_id, "Rebuilding QuickBooks analytics…")
    return refresh_qb_analytics_from_scratch()


def run_warehouse_pallets_task(job_id: str, user_id: int, params: dict[str, Any]) -> dict[str, Any]:
    del user_id
    year = int(params["year"])
    month = int(params["month"])
    _set_message(job_id, f"Refreshing PalletSizes for {year}-{month:02d}…")
    return refresh_warehouse_asn_pallets(only_missing=False, year=year, month=month)


def dispatch(kind: str, job_id: str, user_id: int, params: dict[str, Any]) -> dict[str, Any]:
    if kind == KIND_UPLOAD:
        return run_upload_task(job_id, user_id, params)
    if kind in {KIND_COMMIT_BUDGET, KIND_COMMIT_CUSTOMER, KIND_COMMIT_NEWCUSTOMER}:
        return run_commit_task(job_id, user_id, kind)
    if kind == KIND_ANALYSIS:
        return run_analysis_task(job_id, user_id, params)
    if kind == KIND_QB_REFRESH:
        return run_qb_refresh_task(job_id, user_id)
    if kind == KIND_WAREHOUSE_PALLETS:
        return run_warehouse_pallets_task(job_id, user_id, params)
    raise ValueError(f"Unknown job kind: {kind}")


def public_job_error(exc: BaseException) -> Any:
    if isinstance(exc, FinanceAnalysisPipelineError):
        return exc.to_dict()
    if isinstance(exc, ValueError):
        return str(exc)
    if isinstance(exc, ImportError):
        return (
            "Missing Python dependency for Excel uploads. "
            "Run: pip install -r api/requirements.txt"
        )
    if isinstance(exc, FileNotFoundError):
        return "Uploaded file is no longer available. Please upload it again."
    return f"Job failed: {exc}"
