"""Vistas JSON de Finances (``dashboard_snapshot``) tras el lote ETL de madrugada.

Corre a las **10:20 UTC (05:20 Colombia)**, después del lote de madrugada y
del Bigin 10:00/10:05, **aunque algún ETL haya fallado**: arma summary, charts y
tables_meta con lo que haya en PostgreSQL. El resultado queda en
``etl_sync_run`` (pipeline ``finance_dashboard_snapshots``) para Estado ETL.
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

# Meses hacia atrás (además del mes actual) que se precalculan para la vista.
FINANCE_SNAPSHOT_MONTHS_BACK = 18


def _successful_period_count(snapshots: object) -> int:
    if not isinstance(snapshots, list):
        return 0
    return sum(
        1
        for row in snapshots
        if isinstance(row, dict) and not row.get("error")
    )


def run_sync(*, triggered_by: str = "manual") -> int:
    """Refresca analytics derivadas + snapshots Finances y calienta Redis."""
    from api.app.services.finance.warm_cache import warm_finance_caches
    from api.app.services.snapshot.builder import refresh_module_snapshots

    batch_id = uuid4()
    begin_etl_sync(
        PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
        triggered_by=triggered_by,
        batch_id=batch_id,
    )
    try:
        result = refresh_module_snapshots(
            "finance",
            verbose=True,
            months_back=FINANCE_SNAPSHOT_MONTHS_BACK,
        )
        snapshots = result.get("finance", {}).get("snapshots") or []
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
        warm_finance_caches()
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
