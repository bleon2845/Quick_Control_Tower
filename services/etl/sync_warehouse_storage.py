"""Daily Mintsoft ProductsInLocationReport snapshot for warehouse Storage billing."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from services.etl.sync_run_log import PIPELINE_WAREHOUSE_STORAGE, register_etl_sync
from services.finance_warehouse_io import colombia_today
from services.finance_warehouse_schema import ensure_warehouse_billing_schema
from services.finance_warehouse_storage import refresh_warehouse_storage_snapshot


def run_sync(*, triggered_by: str = "manual", etl_date: date | None = None) -> int:
    ensure_warehouse_billing_schema()
    snap_date = etl_date or colombia_today()
    batch_id = uuid4()
    try:
        result = refresh_warehouse_storage_snapshot(etl_date=snap_date, verbose=True)
        rows = int(result.get("saved") or 0)
        register_etl_sync(
            PIPELINE_WAREHOUSE_STORAGE,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        try:
            from api.app.services.finance.response_cache import invalidate_finance_response_cache

            invalidate_finance_response_cache()
        except Exception:
            pass
        return rows
    except Exception as exc:
        register_etl_sync(
            PIPELINE_WAREHOUSE_STORAGE,
            status="error",
            error_message=str(exc)[:2000],
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    import os

    triggered_by = os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual"
    print(
        f"OK warehouse_storage: {run_sync(triggered_by=triggered_by):,} rows",
        flush=True,
    )
