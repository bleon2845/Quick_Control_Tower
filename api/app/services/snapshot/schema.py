"""Ensure dashboard snapshot tables exist."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

_SCHEMA_CHECK = text(
    """
    SELECT EXISTS (
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_name = 'dashboard_snapshot'
    )
    """
)


def ensure_dashboard_snapshot_schema(*, eng: Engine | None = None) -> None:
    db = eng or engine
    with db.connect() as conn:
        exists = bool(conn.execute(_SCHEMA_CHECK).scalar())
        if exists:
            return
        sql_path = (
            Path(__file__).resolve().parents[4] / "scripts" / "050_dashboard_snapshots.sql"
        )
        if not sql_path.is_file():
            raise FileNotFoundError(f"Snapshot schema script not found: {sql_path}")
        ddl = sql_path.read_text(encoding="utf-8")
        conn.execute(text(ddl))
        conn.commit()
