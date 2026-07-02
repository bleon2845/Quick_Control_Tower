"""Shared helpers for KPI dashboard snapshots."""

from __future__ import annotations

import logging

from services.app_auth_store import AppUser, find_user_by_id

logger = logging.getLogger("qct.kpi.snapshot")


def get_snapshot_build_user() -> AppUser:
    """Company user used when pre-building snapshots (no HTTP request)."""
    user = find_user_by_id(1)
    if user is not None and user.user_type == "company":
        return user
    from sqlalchemy import text

    from services.database import engine

    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id FROM app_users
                WHERE user_type = 'company' AND is_active = true
                ORDER BY id
                LIMIT 1
                """
            )
        ).first()
    if row is not None:
        found = find_user_by_id(int(row[0]))
        if found is not None:
            return found
    if user is not None:
        return user
    raise RuntimeError("No active company user found for KPI snapshot build")
