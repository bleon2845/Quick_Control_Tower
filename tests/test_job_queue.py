"""In-memory job queue: enqueue, reuse lock, worker process."""

from __future__ import annotations

from api.app.jobs.enqueue import JobConflictError, enqueue_analysis, enqueue_job, enqueue_upload
from api.app.jobs.processor import process_job
from api.app.jobs.schema import KIND_ANALYSIS, KIND_QB_REFRESH, KIND_UPLOAD
from api.app.jobs.store import MemoryJobStore, get_job_store, reset_job_store_for_tests


def setup_function() -> None:
    reset_job_store_for_tests(MemoryJobStore())


def teardown_function() -> None:
    reset_job_store_for_tests(None)


def test_enqueue_reuses_active_analysis_job() -> None:
    first, reused_first = enqueue_analysis(
        7,
        year=2026,
        month=8,
        period_label="8/2026",
        sync_full_file=False,
    )
    second, reused_second = enqueue_analysis(
        7,
        year=2026,
        month=7,
        period_label="7/2026",
        sync_full_file=True,
    )
    assert reused_first is False
    assert reused_second is True
    assert first.id == second.id
    assert first.kind == KIND_ANALYSIS


def test_heavy_job_conflict_between_analysis_and_refresh() -> None:
    enqueue_analysis(3, year=2026, month=8, period_label="8/2026", sync_full_file=False)
    try:
        enqueue_job(
            kind=KIND_QB_REFRESH,
            user_id=3,
            params={},
            message="refresh",
            reuse_same_kind=True,
        )
        raise AssertionError("expected conflict")
    except JobConflictError as error:
        assert error.existing is not None
        assert error.existing.kind == KIND_ANALYSIS


def test_worker_processes_upload_and_releases_lock(monkeypatch, tmp_path) -> None:
    called: dict[str, object] = {}

    def fake_upload(user_id: int, kind: str, *, file_bytes: bytes, filename: str) -> dict:
        called["user_id"] = user_id
        called["kind"] = kind
        called["filename"] = filename
        called["n"] = len(file_bytes)
        return {"ok": True, "rows": 4}

    monkeypatch.setattr("api.app.jobs.tasks.upload_finance_file", fake_upload)
    path = tmp_path / "sample.csv"
    path.write_bytes(b"a,b\n1,2\n")
    record, reused = enqueue_upload(
        11,
        upload_kind="budget",
        file_path=str(path),
        filename="sample.csv",
    )
    assert reused is False
    assert record.kind == KIND_UPLOAD
    process_job(record.id)

    done = get_job_store().get(record.id)
    assert done is not None
    assert done.status == "succeeded"
    assert done.result == {"ok": True, "rows": 4}
    assert called["kind"] == "budget"
    assert get_job_store().get_lock(11, "upload.budget") is None


def test_failed_job_stores_value_error(monkeypatch, tmp_path) -> None:
    def boom(*_args, **_kwargs):
        raise ValueError("Load Blue Jay Trucking file first.")

    monkeypatch.setattr("api.app.jobs.tasks.upload_finance_file", boom)
    path = tmp_path / "x.csv"
    path.write_bytes(b"x")
    record, _ = enqueue_job(
        kind=KIND_UPLOAD,
        user_id=2,
        upload_kind="primus",
        params={"uploadKind": "primus", "filePath": str(path), "filename": "x.csv"},
        message="queued",
    )
    process_job(record.id)

    done = get_job_store().get(record.id)
    assert done is not None
    assert done.status == "failed"
    assert "Blue Jay" in str(done.error)
