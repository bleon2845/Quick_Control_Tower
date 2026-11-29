"""Estado de pipelines ETL — lectura de ``etl_sync_run`` para el equipo interno."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from api.app.dependencies import AuthContext, require_company_user, require_page_access
from services.etl.etl_status import ACTIVE_ETL_PIPELINES, classify_etl_health
from services.etl.sync_run_log import fetch_recent_runs, serialize_etl_last_sync, serialize_etl_run, with_duration

router = APIRouter(
    prefix="/etl",
    tags=["etl"],
    dependencies=[Depends(require_page_access("settings"))],
)

_MAX_RUNS = 500


def _latest_success(pipeline: str, latest: dict[str, Any] | None) -> dict[str, Any] | None:
    if latest is not None and str(latest.get("status") or "") == "success":
        return latest
    rows = fetch_recent_runs(limit=1, pipeline=pipeline, status="success")
    return rows[0] if rows else None


@router.get("/status")
def get_etl_status(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict[str, Any]:
    del auth
    now = datetime.now(timezone.utc)
    pipelines: list[dict[str, Any]] = []
    for spec in ACTIVE_ETL_PIPELINES:
        latest_rows = fetch_recent_runs(limit=1, pipeline=spec.pipeline)
        latest = latest_rows[0] if latest_rows else None
        success = _latest_success(spec.pipeline, latest)
        pipelines.append(
            {
                "pipeline": spec.pipeline,
                "labelEs": spec.label_es,
                "labelEn": spec.label_en,
                "intervalHours": spec.interval_hours,
                "health": classify_etl_health(latest, spec, now=now),
                "lastRun": serialize_etl_run(latest),
                "lastSuccess": serialize_etl_last_sync(success),
            }
        )
    return {"pipelines": pipelines}


@router.get("/runs")
def list_etl_runs(
    auth: Annotated[AuthContext, Depends(require_company_user)],
    days: int = Query(default=3, ge=1, le=14),
) -> dict[str, Any]:
    del auth
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = fetch_recent_runs(limit=_MAX_RUNS, since=since)
    runs = []
    for row in rows:
        payload = serialize_etl_run(row)
        if payload is None:
            continue
        runs.append(with_duration(payload, row.get("started_at"), row.get("finished_at")))
    return {
        "days": days,
        "runs": runs,
    }
