"""
Job diario Primus abiertos → Brokerage → Finances.

- ``bookDateFrom`` = fecha del abierto más antiguo en ``primus_shipments_open``
  (bootstrap: ``PRIMUS_OPEN_SYNC_FALLBACK_DAYS``).
- Finalizados (INVOICED / CANCELED / CANCELED BY CARRIER) van a
  ``primus_shipments_closed`` y no se vuelven a perseguir.
- Abiertos se mantienen en ``primus_shipments_open``.

Ejecución:
  python -m services.etl.sync_primus_finance_daily
"""

from __future__ import annotations

import time
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv

    try:
        load_dotenv(_PROJECT_ROOT / ".env")
    except UnicodeDecodeError:
        load_dotenv(_PROJECT_ROOT / ".env", encoding="cp1252")
except ImportError:
    pass

from services.api.primus_dates import iter_month_chunks
from services.api.primus_shipments import fetch_bookings
from services.database import engine
from services.etl.primus_open_closed import (
    apply_open_closed_partition,
    bookings_excluding_closed_ids,
    get_oldest_open_book_date,
    load_closed_bol_ids,
    resolve_open_sync_date_from,
    seed_open_closed_from_shipments,
)
from services.etl.primus_shipments_analytics_transform import refresh_primus_shipments_analytics
from services.etl.schema_bootstrap import ensure_primus_api_schema
from services.etl.sync_primus_api_extract import insert_extract_rows
from services.etl.sync_primus_shipments import upsert_shipments
from services.etl.sync_run_log import (
    PIPELINE_PRIMUS_FINANCE_DAILY,
    PIPELINE_PRIMUS_SHIPMENTS,
    PIPELINE_PRIMUS_SHIPMENTS_ANALYTICS,
    register_etl_sync,
)
from services.finance_db import load_primus_dataframe
from services.finance_primus_analytics import refresh_primus_analytics
from services.finance_primus_from_api import (
    load_finance_primus_dataframe_from_open,
    sync_finance_primus_from_open,
)


def run_sync(*, triggered_by: str = "scheduler", today: date | None = None) -> dict[str, int]:
    day = today or date.today()
    t0 = time.perf_counter()
    try:
        ensure_primus_api_schema(engine)

        seed = seed_open_closed_from_shipments()
        if seed.get("seeded"):
            print(
                f"Seed open/closed from primus_shipments: "
                f"open={seed.get('open_upserted')}; closed={seed.get('closed_upserted')}"
            )

        date_from = resolve_open_sync_date_from(today=day)
        date_to = day
        oldest = get_oldest_open_book_date()
        anchor = (
            f"oldest_open={oldest.isoformat()}"
            if oldest is not None
            else "bootstrap_fallback"
        )
        print(
            f"\n=== Primus Finance daily ({date_from} -> {date_to}) "
            f"[{anchor}] ===\n"
        )

        batch_id = (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:8]
        )
        extract_rows = 0
        shipment_rows = 0
        analytics_rows = 0
        open_upserted = 0
        closed_upserted = 0
        skipped_closed = 0

        for chunk_from, chunk_to in iter_month_chunks(date_from, date_to):
            print(f"  chunk {chunk_from} -> {chunk_to}…")
            closed_before = load_closed_bol_ids()
            bookings = fetch_bookings(
                book_date_from=chunk_from.isoformat(),
                book_date_to=chunk_to.isoformat(),
            )
            pursued = bookings_excluding_closed_ids(bookings, closed_before)
            print(
                f"    api={len(bookings)}; pursue={len(pursued)}; "
                f"skip_closed={len(bookings) - len(pursued)}"
            )

            extract_rows += insert_extract_rows(
                pursued,
                batch_id=batch_id,
                book_date_from=chunk_from,
                book_date_to=chunk_to,
            )
            shipment_rows += upsert_shipments(
                pursued,
                book_date_from=chunk_from,
                book_date_to=chunk_to,
            )
            part = apply_open_closed_partition(bookings)
            open_upserted += int(part["open_upserted"])
            closed_upserted += int(part["closed_upserted"])
            skipped_closed += int(part["skipped_already_closed"])

            analytics_rows += refresh_primus_shipments_analytics(
                book_date_from=chunk_from,
                book_date_to=chunk_to,
            )

        register_etl_sync(
            PIPELINE_PRIMUS_SHIPMENTS,
            status="success",
            rows_upserted=shipment_rows,
            triggered_by=triggered_by,
        )
        register_etl_sync(
            PIPELINE_PRIMUS_SHIPMENTS_ANALYTICS,
            status="success",
            rows_upserted=analytics_rows,
            triggered_by=triggered_by,
        )

        finance_rows = sync_finance_primus_from_open(today=day)
        finance_df = load_finance_primus_dataframe_from_open(today=day)
        primus_analytics_rows = 0
        if not finance_df.empty:
            primus_analytics_rows = refresh_primus_analytics(load_primus_dataframe())

        result = {
            "extract_rows": extract_rows,
            "shipment_rows": shipment_rows,
            "analytics_rows": analytics_rows,
            "open_upserted": open_upserted,
            "closed_upserted": closed_upserted,
            "skipped_already_closed": skipped_closed,
            "finance_open_rows": finance_rows,
            "primus_analytics_rows": primus_analytics_rows,
        }
        register_etl_sync(
            PIPELINE_PRIMUS_FINANCE_DAILY,
            status="success",
            rows_upserted=finance_rows,
            triggered_by=triggered_by,
        )
        print(
            f"\nDAILY OK — pursue_shipments={shipment_rows}; "
            f"open={open_upserted}; closed_new={closed_upserted}; "
            f"skipped_closed={skipped_closed}; finance_from_open={finance_rows}; "
            f"{(time.perf_counter() - t0):.1f}s"
        )
        return result
    except Exception as exc:
        register_etl_sync(
            PIPELINE_PRIMUS_FINANCE_DAILY,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    run_sync(triggered_by="manual")
