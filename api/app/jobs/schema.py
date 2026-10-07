"""Job record and kind constants for the Finance background queue."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

JobStatus = Literal["queued", "running", "succeeded", "failed"]

KIND_UPLOAD = "finance.upload"
KIND_COMMIT_BUDGET = "finance.commit_budget"
KIND_COMMIT_CUSTOMER = "finance.commit_customer"
KIND_COMMIT_NEWCUSTOMER = "finance.commit_newcustomer"
KIND_ANALYSIS = "finance.analysis"
KIND_QB_REFRESH = "finance.qb_refresh"
KIND_WAREHOUSE_PALLETS = "finance.warehouse_pallets"

QUEUE_UPLOADS = "uploads"
QUEUE_ANALYTICS = "analytics"

HEAVY_KINDS = frozenset({KIND_ANALYSIS, KIND_QB_REFRESH, KIND_COMMIT_CUSTOMER})

KIND_TO_QUEUE: dict[str, str] = {
    KIND_UPLOAD: QUEUE_UPLOADS,
    KIND_COMMIT_BUDGET: QUEUE_UPLOADS,
    KIND_COMMIT_NEWCUSTOMER: QUEUE_UPLOADS,
    KIND_COMMIT_CUSTOMER: QUEUE_ANALYTICS,
    KIND_ANALYSIS: QUEUE_ANALYTICS,
    KIND_QB_REFRESH: QUEUE_ANALYTICS,
    KIND_WAREHOUSE_PALLETS: QUEUE_ANALYTICS,
}

JOB_TTL_SECONDS = 24 * 60 * 60


def lock_group_for(kind: str, *, upload_kind: str | None = None) -> str:
    if kind == KIND_UPLOAD:
        return f"upload.{upload_kind or 'file'}"
    if kind in HEAVY_KINDS:
        return "heavy"
    if kind == KIND_COMMIT_BUDGET:
        return "commit.budget"
    if kind == KIND_COMMIT_NEWCUSTOMER:
        return "commit.newcustomer"
    if kind == KIND_WAREHOUSE_PALLETS:
        return "warehouse.pallets"
    return kind


@dataclass
class JobProgress:
    done: int = 0
    total: int = 1
    message: str = ""
    pipeline: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "done": self.done,
            "total": self.total,
            "message": self.message,
            "pipeline": self.pipeline,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> JobProgress:
        data = raw or {}
        pipeline = data.get("pipeline")
        return cls(
            done=int(data.get("done") or 0),
            total=max(1, int(data.get("total") or 1)),
            message=str(data.get("message") or ""),
            pipeline=pipeline if isinstance(pipeline, dict) else None,
        )


@dataclass
class JobRecord:
    id: str
    kind: str
    queue: str
    user_id: int
    status: JobStatus
    progress: JobProgress = field(default_factory=JobProgress)
    params: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: Any = None
    created_at: str = ""
    updated_at: str = ""
    started_at: str | None = None
    finished_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "queue": self.queue,
            "userId": self.user_id,
            "status": self.status,
            "progress": self.progress.to_dict(),
            "params": self.params,
            "result": self.result,
            "error": self.error,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
            "startedAt": self.started_at,
            "finishedAt": self.finished_at,
        }

    def to_public_dict(self, *, reused: bool = False) -> dict[str, Any]:
        payload = self.to_dict()
        params = payload.pop("params", None) or {}
        upload_kind = params.get("uploadKind")
        if upload_kind:
            payload["uploadKind"] = upload_kind
        payload["reused"] = reused
        return payload

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> JobRecord:
        return cls(
            id=str(raw["id"]),
            kind=str(raw["kind"]),
            queue=str(raw.get("queue") or QUEUE_UPLOADS),
            user_id=int(raw["userId"]),
            status=raw.get("status") or "queued",  # type: ignore[arg-type]
            progress=JobProgress.from_dict(raw.get("progress")),
            params=dict(raw.get("params") or {}),
            result=raw.get("result") if isinstance(raw.get("result"), dict) else None,
            error=raw.get("error"),
            created_at=str(raw.get("createdAt") or ""),
            updated_at=str(raw.get("updatedAt") or ""),
            started_at=raw.get("startedAt"),
            finished_at=raw.get("finishedAt"),
        )


def pipeline_progress(payload: dict[str, Any] | None) -> JobProgress:
    steps = list((payload or {}).get("steps") or [])
    total = max(1, len(steps))
    done = sum(
        1
        for step in steps
        if str(step.get("status") or "") in {"completed", "skipped", "error"}
    )
    running = next((step for step in steps if step.get("status") == "running"), None)
    message = ""
    if isinstance(running, dict):
        message = str(running.get("label") or "Running…")
    elif done >= total:
        message = "Finishing…"
    else:
        message = "Queued"
    return JobProgress(done=done, total=total, message=message, pipeline=payload)
