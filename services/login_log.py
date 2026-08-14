"""Authentication audit log persisted in PostgreSQL."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

logger = logging.getLogger(__name__)

LoginEventType = Literal[
    "login_success",
    "login_failed_password",
    "login_failed_2fa",
    "logout",
    "password_reset",
    "password_setup",
    "session_refresh",
]

__all__ = [
    "LoginEventType",
    "ensure_login_log_schema",
    "record_login_event",
    "list_recent_logins",
    "list_user_login_history",
]


def ensure_login_log_schema(eng: Engine | None = None) -> None:
    from pathlib import Path

    from services.etl.schema_bootstrap import _sql_statements

    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "043_app_auth_login_log.sql"
    body = path.read_text(encoding="utf-8")
    with db.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def record_login_event(
    *,
    event_type: LoginEventType,
    email: str,
    user_id: int | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    metadata: dict[str, Any] | None = None,
    eng: Engine | None = None,
) -> None:
    db = eng or engine
    meta_json = json.dumps(metadata) if metadata else None
    with db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO app_login_log (
                    user_id, email, event_type, ip_address, user_agent, metadata
                ) VALUES (
                    :user_id, :email, :event_type,
                    CAST(:ip_address AS inet),
                    :user_agent,
                    CAST(:metadata AS jsonb)
                )
                """
            ),
            {
                "user_id": user_id,
                "email": _normalize_email(email),
                "event_type": event_type,
                "ip_address": ip_address or None,
                "user_agent": (user_agent or "")[:2000] or None,
                "metadata": meta_json,
            },
        )
    logger.info(
        "Auth event %s user_id=%s email=%s ip=%s",
        event_type,
        user_id,
        email,
        ip_address,
    )


def list_recent_logins(
    *,
    limit: int = 50,
    event_type: LoginEventType | None = "login_success",
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    db = eng or engine
    limit = max(1, min(limit, 500))
    query = """
        SELECT
            l.id,
            l.user_id,
            l.email,
            l.event_type,
            l.ip_address::text AS ip_address,
            l.user_agent,
            l.metadata,
            l.created_at,
            u.user_type,
            u.client_shortname
        FROM app_login_log l
        LEFT JOIN app_users u ON u.id = l.user_id
    """
    params: dict[str, Any] = {"limit": limit}
    if event_type:
        query += " WHERE l.event_type = :event_type"
        params["event_type"] = event_type
    query += " ORDER BY l.created_at DESC LIMIT :limit"

    with db.connect() as conn:
        rows = conn.execute(text(query), params).mappings().all()
    return [dict(row) for row in rows]


def list_user_login_history(
    user_id: int,
    *,
    limit: int = 20,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    db = eng or engine
    limit = max(1, min(limit, 200))
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    id,
                    user_id,
                    email,
                    event_type,
                    ip_address::text AS ip_address,
                    user_agent,
                    metadata,
                    created_at
                FROM app_login_log
                WHERE user_id = :user_id
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "limit": limit},
        ).mappings().all()
    return [dict(row) for row in rows]
