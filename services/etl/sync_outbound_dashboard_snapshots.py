"""Vistas JSON de Outbound (``dashboard_snapshot``) tras el primer orders del día.

Corre en subprocess propio a :05 UTC (11:05–23:05) para no compartir el tope
de 1G del contenedor con ``mintsoft_orders`` in-process (SIGKILL -9). Timeout
corto para no pisar ASN (:30) ni el orders de la hora siguiente (:00).
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from services.etl.sync_run_log import (
    PIPELINE_MINTSOFT_ORDERS,
    PIPELINE_MINTSOFT_ORDERS_NEW,
    PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
    begin_etl_sync,
    fetch_recent_runs,
    finish_etl_sync,
)

logger = logging.getLogger("qct.etl.outbound_dashboard_snapshots")

COLOMBIA_TZ = ZoneInfo("America/Bogota")
SNAPSHOT_TIMEOUT_S = 12 * 60
ASN_DURATION_S = 15 * 60
ASN_SLOTS_UTC = ((12, 30), (17, 30), (22, 30))


def colombia_day_bounds_utc(
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    else:
        clock = clock.astimezone(timezone.utc)
    local = clock.astimezone(COLOMBIA_TZ)
    start_local = datetime(local.year, local.month, local.day, tzinfo=COLOMBIA_TZ)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def _as_utc(value: object) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _in_colombia_day(ts: datetime | None, start: datetime, end: datetime) -> bool:
    aware = _as_utc(ts)
    if aware is None:
        return False
    return start <= aware < end


def pipeline_success_on_colombia_day(
    pipeline: str,
    now: datetime | None = None,
) -> bool:
    start, end = colombia_day_bounds_utc(now)
    rows = fetch_recent_runs(limit=40, pipeline=pipeline, status="success")
    return any(_in_colombia_day(row.get("finished_at"), start, end) for row in rows)


def pipeline_currently_running(
    pipeline: str,
    now: datetime | None = None,
    *,
    stale_seconds: int = SNAPSHOT_TIMEOUT_S,
) -> bool:
    rows = fetch_recent_runs(limit=1, pipeline=pipeline, status="running")
    if not rows:
        return False
    started = _as_utc(rows[0].get("started_at"))
    if started is None:
        return True
    clock = now or datetime.now(timezone.utc)
    clock = _as_utc(clock) or clock
    return (clock - started).total_seconds() < stale_seconds


def snapshot_currently_running(
    now: datetime | None = None,
    *,
    stale_seconds: int = SNAPSHOT_TIMEOUT_S,
) -> bool:
    return pipeline_currently_running(
        PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
        now,
        stale_seconds=stale_seconds,
    )


def snapshot_window_conflicts(
    now: datetime | None = None,
    *,
    timeout_s: int = SNAPSHOT_TIMEOUT_S,
) -> str | None:
    """Skip if this run would overlap ASN :30 or the next orders :00."""
    clock = _as_utc(now or datetime.now(timezone.utc))
    if clock is None:
        return None
    snap_end = clock + timedelta(seconds=timeout_s)
    for hour, minute in ASN_SLOTS_UTC:
        start = clock.replace(hour=hour, minute=minute, second=0, microsecond=0)
        end = start + timedelta(seconds=ASN_DURATION_S)
        if clock < end and snap_end > start:
            return "asn"
    next_orders = clock.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    if 11 <= next_orders.hour <= 23 and clock < next_orders < snap_end:
        return "orders"
    return None


def outbound_dashboard_snapshots_needed(
    *,
    now: datetime | None = None,
) -> tuple[bool, str]:
    """True only after the first orders success of the Colombia day, once."""
    if pipeline_success_on_colombia_day(PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS, now):
        return False, "already_success_today"
    if not pipeline_success_on_colombia_day(PIPELINE_MINTSOFT_ORDERS, now):
        return False, "waiting_first_orders"
    if snapshot_currently_running(now):
        return False, "already_running"
    if pipeline_currently_running(PIPELINE_MINTSOFT_ORDERS, now, stale_seconds=15 * 60):
        return False, "defer_orders_running"
    if pipeline_currently_running(
        PIPELINE_MINTSOFT_ORDERS_NEW, now, stale_seconds=15 * 60
    ):
        return False, "defer_orders_new_running"
    conflict = snapshot_window_conflicts(now)
    if conflict:
        return False, f"defer_{conflict}"
    return True, "first_orders_ready"


def _successful_client_count(results: object) -> int:
    if not isinstance(results, list):
        return 0
    return sum(
        1
        for row in results
        if isinstance(row, dict) and not row.get("error")
    )


def _all_client_written(results: object) -> bool:
    if not isinstance(results, list):
        return False
    for row in results:
        if not isinstance(row, dict) or row.get("error"):
            continue
        filters = row.get("filters") or {}
        if str(filters.get("client") or "").upper() == "ALL":
            return True
    return False


def run_sync(*, triggered_by: str = "manual") -> int:
    """Arma JSON All + BENECASA + LANDERS + SALONIN del mes operativo Colombia."""
    from api.app.services.kpi.outbound_snapshot_service import build_all_outbound_snapshots

    batch_id = uuid4()
    begin_etl_sync(
        PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
        triggered_by=triggered_by,
        batch_id=batch_id,
    )
    try:
        results = build_all_outbound_snapshots()
        rows = _successful_client_count(results)
        failed = [
            row
            for row in results
            if isinstance(row, dict) and row.get("error")
        ]
        if not _all_client_written(results):
            raise RuntimeError(
                "Outbound All snapshot was not written"
                + (f" ({len(failed)} client error(s))" if failed else "")
            )
        finish_etl_sync(
            PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        logger.info("Outbound dashboard snapshots refreshed (%s views)", rows)
        return rows
    except Exception as exc:
        finish_etl_sync(
            PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
            status="error",
            error_message=str(exc)[:2000],
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    triggered_by = os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual"
    count = run_sync(triggered_by=triggered_by)
    print(f"OK outbound_dashboard_snapshots: {count} view(s)", flush=True)
