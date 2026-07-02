"""Dashboard snapshot status API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from api.app.dependencies import AuthContext, require_company_user
from api.app.services.kpi.observability import snapshot_metrics as kpi_metrics
from api.app.services.snapshot.observability import snapshot_metrics as dash_metrics
from api.app.services.snapshot.store import snapshot_status

router = APIRouter(prefix="/snapshots", tags=["snapshots"])


@router.get("/status")
def snapshots_status(
    auth: Annotated[AuthContext, Depends(require_company_user)],
) -> dict:
    del auth
    return {
        "storage": snapshot_status(),
        "snapshotAccess": dash_metrics(),
        "kpi": kpi_metrics(),
    }
