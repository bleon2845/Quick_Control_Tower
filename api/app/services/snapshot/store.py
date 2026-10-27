"""PostgreSQL persistence for dashboard snapshots."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from api.app.services.snapshot.observability import record_snapshot_access
from api.app.services.snapshot.schema import ensure_dashboard_snapshot_schema
from services.database import engine

logger = logging.getLogger("qct.snapshot.store")

ModuleName = Literal["finance", "inbound", "outbound"]
StreamSection = Literal["summary", "charts", "tables_meta"]

_UPSERT_SQL = text(
    """
    INSERT INTO dashboard_snapshot (
        module, snapshot_key, section, period_year, period_month,
        filter_json, payload, built_at, source_token
    ) VALUES (
        :module, :snapshot_key, :section, :period_year, :period_month,
        CAST(:filter_json AS jsonb), CAST(:payload AS jsonb), :built_at, :source_token
    )
    ON CONFLICT (module, snapshot_key, section) DO UPDATE SET
        period_year = EXCLUDED.period_year,
        period_month = EXCLUDED.period_month,
        filter_json = EXCLUDED.filter_json,
        payload = EXCLUDED.payload,
        built_at = EXCLUDED.built_at,
        source_token = EXCLUDED.source_token
    """
)

_READ_SECTION_SQL = text(
    """
    SELECT payload, source_token, built_at
    FROM dashboard_snapshot
    WHERE module = :module
      AND snapshot_key = :snapshot_key
      AND section = :section
    """
)


def upsert_snapshot_section(
    *,
    module: ModuleName,
    snapshot_key: str,
    section: str,
    payload: dict[str, Any],
    filter_json: dict[str, Any],
    source_token: str,
    period_year: int | None = None,
    period_month: int | None = None,
    eng: Engine | None = None,
) -> None:
    ensure_dashboard_snapshot_schema(eng=eng)
    db = eng or engine
    now = datetime.now(timezone.utc)
    with db.connect() as conn:
        conn.execute(
            _UPSERT_SQL,
            {
                "module": module,
                "snapshot_key": snapshot_key,
                "section": section,
                "period_year": period_year,
                "period_month": period_month,
                "filter_json": json.dumps(filter_json, default=str),
                "payload": json.dumps(payload, default=str),
                "built_at": now,
                "source_token": source_token,
            },
        )
        conn.commit()


def _decode_snapshot_payload(payload: Any) -> dict[str, Any] | None:
    if isinstance(payload, str):
        return json.loads(payload)
    if isinstance(payload, dict):
        return payload
    if payload is None:
        return None
    return dict(payload)


def read_snapshot_section(
    *,
    module: ModuleName,
    snapshot_key: str,
    section: str,
    expected_token: str,
    require_fresh_token: bool = True,
    eng: Engine | None = None,
) -> dict[str, Any] | None:
    ensure_dashboard_snapshot_schema(eng=eng)
    db = eng or engine
    try:
        with db.connect() as conn:
            row = conn.execute(
                _READ_SECTION_SQL,
                {"module": module, "snapshot_key": snapshot_key, "section": section},
            ).mappings().first()
    except Exception:
        logger.exception("Failed reading snapshot %s/%s/%s", module, snapshot_key, section)
        record_snapshot_access(module=module, hit=False)
        return None

    if row is None:
        record_snapshot_access(module=module, hit=False)
        return None

    stored_token = str(row["source_token"] or "")
    token_mismatch = bool(expected_token) and stored_token != expected_token
    if token_mismatch and require_fresh_token:
        logger.warning(
            "Snapshot token mismatch for %s/%s/%s — stale snapshot",
            module,
            snapshot_key,
            section,
        )
        record_snapshot_access(module=module, hit=False, stale=True)
        return None

    if token_mismatch:
        logger.warning(
            "Snapshot token mismatch for %s/%s/%s — serving last built view",
            module,
            snapshot_key,
            section,
        )
        record_snapshot_access(module=module, hit=True, stale=True)
    else:
        record_snapshot_access(module=module, hit=True)

    return _decode_snapshot_payload(row["payload"])


def read_snapshot_stream_sections(
    *,
    module: ModuleName,
    snapshot_key: str,
    expected_token: str,
    require_fresh_token: bool = True,
    eng: Engine | None = None,
) -> dict[StreamSection, dict[str, Any] | None]:
    sections: dict[StreamSection, dict[str, Any] | None] = {}
    for section in ("summary", "charts", "tables_meta"):
        sections[section] = read_snapshot_section(
            module=module,
            snapshot_key=snapshot_key,
            section=section,
            expected_token=expected_token,
            require_fresh_token=require_fresh_token,
            eng=eng,
        )
    return sections


def delete_module_snapshots(
    module: ModuleName,
    *,
    snapshot_key: str | None = None,
    eng: Engine | None = None,
) -> int:
    ensure_dashboard_snapshot_schema(eng=eng)
    db = eng or engine
    if snapshot_key:
        sql = text(
            "DELETE FROM dashboard_snapshot WHERE module = :module AND snapshot_key = :key"
        )
        params = {"module": module, "key": snapshot_key}
    else:
        sql = text("DELETE FROM dashboard_snapshot WHERE module = :module")
        params = {"module": module}
    with db.connect() as conn:
        result = conn.execute(sql, params)
        conn.commit()
        return int(result.rowcount or 0)


def write_run_start(*, module: str, eng: Engine | None = None) -> int:
    ensure_dashboard_snapshot_schema(eng=eng)
    db = eng or engine
    with db.connect() as conn:
        run_id = conn.execute(
            text(
                """
                INSERT INTO dashboard_snapshot_run (module, status)
                VALUES (:module, 'running')
                RETURNING id
                """
            ),
            {"module": module},
        ).scalar()
        conn.commit()
        return int(run_id)


def write_run_finish(
    run_id: int,
    *,
    status: str,
    steps_json: dict[str, Any] | None = None,
    error: str | None = None,
    eng: Engine | None = None,
) -> None:
    ensure_dashboard_snapshot_schema(eng=eng)
    db = eng or engine
    with db.connect() as conn:
        conn.execute(
            text(
                """
                UPDATE dashboard_snapshot_run
                SET finished_at = now(),
                    status = :status,
                    steps_json = CAST(:steps_json AS jsonb),
                    error = :error
                WHERE id = :id
                """
            ),
            {
                "id": run_id,
                "status": status,
                "steps_json": json.dumps(steps_json or {}, default=str),
                "error": error,
            },
        )
        conn.commit()


def snapshot_status(*, eng: Engine | None = None) -> dict[str, Any]:
    ensure_dashboard_snapshot_schema(eng=eng)
    db = eng or engine
    with db.connect() as conn:
        counts = conn.execute(
            text(
                """
                SELECT module, COUNT(*) AS sections, MAX(built_at) AS latest_built
                FROM dashboard_snapshot
                GROUP BY module
                ORDER BY module
                """
            )
        ).mappings().all()
        runs = conn.execute(
            text(
                """
                SELECT DISTINCT ON (module)
                    module, id, started_at, finished_at, status, steps_json, error
                FROM dashboard_snapshot_run
                ORDER BY module, started_at DESC
                """
            )
        ).mappings().all()
    return {
        "modules": [dict(r) for r in counts],
        "lastRuns": [dict(r) for r in runs],
    }
