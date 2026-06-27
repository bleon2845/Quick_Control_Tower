"""Dashboard API routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from api.app.dependencies import AuthContext, require_auth_context
from services.profile_dashboard import build_auth_user_payload

router = APIRouter(prefix="/dashboards", tags=["dashboards"])


@router.get("")
def list_dashboards(
    auth: Annotated[AuthContext, Depends(require_auth_context)],
) -> dict[str, Any]:
    user = build_auth_user_payload(auth.user.id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {
        "dashboards": user["dashboards"],
        "userType": user["userType"],
        "clientShortname": user["clientShortname"],
    }


@router.get("/{dashboard_key}")
def get_dashboard(
    dashboard_key: str,
    auth: Annotated[AuthContext, Depends(require_auth_context)],
) -> dict[str, Any]:
    user = build_auth_user_payload(auth.user.id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    dashboard = next(
        (d for d in user["dashboards"] if d["dashboardKey"] == dashboard_key),
        None,
    )
    if dashboard is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    return {
        "dashboard": dashboard,
        "userType": user["userType"],
        "clientShortname": user["clientShortname"],
    }
