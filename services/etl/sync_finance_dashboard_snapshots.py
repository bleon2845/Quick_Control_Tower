"""Vistas JSON de Finances (``dashboard_snapshot``) tras el lote ETL de madrugada.

Corre a las **10:20 UTC (05:20 Colombia)**, después del lote de madrugada y
del Bigin 10:00/10:05, **aunque algún ETL haya fallado**. No reconstruye
analytics QBO desde cero ni 18 meses: solo el snapshot de clientes no
facturados y el JSON del mes default (regla día 10) más el último Analysis.
El resultado queda en ``etl_sync_run`` (pipeline ``finance_dashboard_snapshots``).
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from uuid import uuid4

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from services.etl.sync_run_log import (
    PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
    begin_etl_sync,
    finish_etl_sync,
)

logger = logging.getLogger("qct.etl.finance_dashboard_snapshots")


def _successful_period_count(snapshots: object) -> int:
    if not isinstance(snapshots, list):
        return 0
    return sum(
        1
        for row in snapshots
        if isinstance(row, dict) and not row.get("error")
    )


def _refresh_inactive_for_periods(periods: list[tuple[int, int]]) -> int:
    from services.finance_customer_inactive_bl import (
        inactive_snapshot_periods_for_sync,
        refresh_customer_inactive_bl_snapshot_for_periods,
    )

    targets = inactive_snapshot_periods_for_sync(set(periods))
    return refresh_customer_inactive_bl_snapshot_for_periods(targets)


def _build_period_snapshots(periods: list[tuple[int, int]]) -> list[dict]:
    from api.app.services.finance.snapshot_service import build_finance_snapshots_for_period

    snapshots: list[dict] = []
    for year, month in periods:
        try:
            snapshots.append(build_finance_snapshots_for_period(year, month))
        except Exception as exc:
            logger.exception("Finance snapshot failed for %s-%02d", year, month)
            snapshots.append({"year": year, "month": month, "error": str(exc)})
    return snapshots


def run_sync(*, triggered_by: str = "manual") -> int:
    """Refresca Not Yet Invoiced, JSON del mes visible y Redis."""
    from api.app.services.finance.warm_cache import (
        default_finance_warm_periods,
        warm_finance_caches,
    )

    batch_id = uuid4()
    begin_etl_sync(
        PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
        triggered_by=triggered_by,
        batch_id=batch_id,
    )
    try:
        periods = default_finance_warm_periods()
        if not periods:
            raise RuntimeError("No finance snapshot periods resolved")
        inactive_rows = _refresh_inactive_for_periods(periods)
        logger.info(
            "Inactive customer snapshot refreshed (%s rows) for %s",
            inactive_rows,
            periods,
        )
        snapshots = _build_period_snapshots(periods)
        rows = _successful_period_count(snapshots)
        failed = [
            row
            for row in snapshots
            if isinstance(row, dict) and row.get("error")
        ]
        if rows == 0:
            raise RuntimeError(
                "No finance dashboard snapshots were written"
                + (f" ({len(failed)} period error(s))" if failed else "")
            )
        warm_finance_caches(periods=periods)
        finish_etl_sync(
            PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        logger.info("Finance dashboard snapshots refreshed (%s periods)", rows)
        return rows
    except Exception as exc:
        finish_etl_sync(
            PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
            status="error",
            error_message=str(exc)[:2000],
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    triggered_by = os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual"
    count = run_sync(triggered_by=triggered_by)
    print(f"OK finance_dashboard_snapshots: {count} period(s)", flush=True)
