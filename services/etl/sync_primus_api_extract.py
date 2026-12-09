"""
Carga inicial / validación: Primus Shipments API → ``primus_api_extract`` (historial).

No escribe en Finances. Opcionalmente puede reflejar a ``primus_shipments``.

Ejecución:
  python -m services.etl.sync_primus_api_extract
  python -m services.etl.sync_primus_api_extract --start 2026-01-01 --end 2026-08-18
  python -m services.etl.sync_primus_api_extract --also-shipments
"""

from __future__ import annotations

import time
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv

    try:
        load_dotenv(_PROJECT_ROOT / ".env")
    except UnicodeDecodeError:
        load_dotenv(_PROJECT_ROOT / ".env", encoding="cp1252")
except ImportError:
    pass

import pandas as pd
from sqlalchemy import text

from services.api.primus_dates import current_month_range, iter_month_chunks
from services.api.primus_shipments import fetch_bookings
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.primus_sales_rep import resolve_sales_rep_name
from services.etl.schema_bootstrap import ensure_primus_api_extract_schema, ensure_primus_api_schema
from services.etl.sync_run_log import PIPELINE_PRIMUS_API_EXTRACT, register_etl_sync
from services.finance_analytics_persist import bulk_execute_records

_INSERT_SQL = text(
    """
    INSERT INTO raw.primus_api_extract (
        extract_batch_id, bol_id, bol_number, shipment_mode,
        last_status_internal, last_status_external,
        bill_to_amount, invoice_amount, customer_quote_amount, vendor_cost,
        book_date, book_date_from, book_date_to,
        user_name, third_party_name, payload, extracted_at
    )
    VALUES (
        :extract_batch_id, :bol_id, :bol_number, :shipment_mode,
        :last_status_internal, :last_status_external,
        :bill_to_amount, :invoice_amount, :customer_quote_amount, :vendor_cost,
        :book_date, :book_date_from, :book_date_to,
        :user_name, :third_party_name, CAST(:payload AS jsonb), now()
    )
    """
)


def _sql_value(val: object) -> object:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return val


def _as_int(val: object) -> int | None:
    val = _sql_value(val)
    if val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _as_float(val: object) -> float | None:
    val = _sql_value(val)
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _as_timestamptz(val: object) -> datetime | None:
    val = _sql_value(val)
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    ts = pd.to_datetime(val, errors="coerce", utc=True)
    if pd.isna(ts):
        return None
    return ts.to_pydatetime()


def _nested(row: dict[str, Any], key: str) -> dict[str, Any]:
    val = row.get(key)
    return val if isinstance(val, dict) else {}


def _row_to_extract_params(
    row: dict[str, Any],
    *,
    batch_id: str,
    book_date_from: date,
    book_date_to: date,
) -> dict[str, Any] | None:
    bol_id = _as_int(row.get("BOLId"))
    if bol_id is None:
        return None
    tracking = _nested(row, "trackingInformation")
    accounting = _nested(row, "accountingInformation")
    vendor = _nested(row, "vendor")
    third_party = _nested(row, "thirdParty")
    invoice_amount = _as_float(accounting.get("invoiceAmount"))
    customer_quote_amount = _as_float(accounting.get("customerQuoteAmount"))
    bill_to = invoice_amount if invoice_amount and invoice_amount > 0 else customer_quote_amount
    bol_number = _sql_value(row.get("BOLNumber"))
    if bol_number is not None:
        bol_number = str(bol_number)
    return {
        "extract_batch_id": batch_id,
        "bol_id": bol_id,
        "bol_number": bol_number,
        "shipment_mode": _sql_value(row.get("shipmentMode")),
        "last_status_internal": _sql_value(tracking.get("lastStatusInternal")),
        "last_status_external": _sql_value(tracking.get("lastStatusExternal")),
        "bill_to_amount": bill_to,
        "invoice_amount": invoice_amount,
        "customer_quote_amount": customer_quote_amount,
        "vendor_cost": _as_float(vendor.get("cost")),
        "book_date": _as_timestamptz(tracking.get("bookDate")),
        "book_date_from": book_date_from,
        "book_date_to": book_date_to,
        "user_name": resolve_sales_rep_name(row),
        "third_party_name": _sql_value(third_party.get("name")),
        "payload": dumps_jsonb(row),
    }


def insert_extract_rows(
    bookings: list[dict[str, Any]],
    *,
    batch_id: str,
    book_date_from: date,
    book_date_to: date,
) -> int:
    records: list[dict[str, Any]] = []
    for row in bookings:
        if not isinstance(row, dict):
            continue
        params = _row_to_extract_params(
            row,
            batch_id=batch_id,
            book_date_from=book_date_from,
            book_date_to=book_date_to,
        )
        if params is not None:
            records.append(params)
    if not records:
        return 0
    with engine.begin() as conn:
        bulk_execute_records(conn, _INSERT_SQL, records, batch_size=200)
    return len(records)


def run_sync(
    *,
    triggered_by: str = "manual",
    date_from: date | None = None,
    date_to: date | None = None,
    also_shipments: bool = False,
    use_open_anchor: bool = False,
) -> int:
    """
    Extrae API → ``primus_api_extract``.

    Si ``use_open_anchor`` y no hay fechas, ``date_from`` = abierto más antiguo.
    Si ``also_shipments``, aplica partición open/closed y no persigue cerrados.
    """
    from datetime import timezone

    from services.etl.primus_open_closed import (
        apply_open_closed_partition,
        bookings_excluding_closed_ids,
        load_closed_bol_ids,
        resolve_open_sync_date_from,
    )

    try:
        t0 = time.perf_counter()
        if date_from is None or date_to is None:
            if use_open_anchor:
                today = date.today()
                date_from = resolve_open_sync_date_from(today=today)
                date_to = today
            else:
                date_from, date_to = current_month_range()

        ensure_primus_api_extract_schema(engine)
        if also_shipments or use_open_anchor:
            ensure_primus_api_schema(engine)

        batch_id = (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:8]
        )
        total = 0
        print(f"\nPrimus API extract batch={batch_id} ({date_from} -> {date_to})\n")

        for chunk_from, chunk_to in iter_month_chunks(date_from, date_to):
            print(f"  chunk {chunk_from} -> {chunk_to}…")
            closed_before = load_closed_bol_ids() if also_shipments else set()
            bookings = fetch_bookings(
                book_date_from=chunk_from.isoformat(),
                book_date_to=chunk_to.isoformat(),
            )
            pursued = (
                bookings_excluding_closed_ids(bookings, closed_before)
                if also_shipments
                else bookings
            )
            n = insert_extract_rows(
                pursued,
                batch_id=batch_id,
                book_date_from=chunk_from,
                book_date_to=chunk_to,
            )
            total += n
            print(f"    extract rows={n} (api={len(bookings)})")

            if also_shipments:
                from services.etl.sync_primus_shipments import upsert_shipments
                from services.etl.primus_shipments_analytics_transform import (
                    refresh_primus_shipments_analytics,
                )

                upsert_shipments(
                    pursued,
                    book_date_from=chunk_from,
                    book_date_to=chunk_to,
                )
                part = apply_open_closed_partition(bookings)
                print(
                    f"    open={part['open_upserted']}; "
                    f"closed_new={part['closed_upserted']}; "
                    f"skip_closed={part['skipped_already_closed']}"
                )
                refresh_primus_shipments_analytics(
                    book_date_from=chunk_from,
                    book_date_to=chunk_to,
                )

        register_etl_sync(
            PIPELINE_PRIMUS_API_EXTRACT,
            status="success",
            rows_upserted=total,
            triggered_by=triggered_by,
        )
        print(f"\nEXTRACT OK — rows={total}; {(time.perf_counter() - t0):.1f}s; batch={batch_id}")
        return total
    except Exception as exc:
        register_etl_sync(
            PIPELINE_PRIMUS_API_EXTRACT,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Primus API → primus_api_extract (historial)")
    parser.add_argument("--start", type=str, default=None, help="YYYY-MM-DD")
    parser.add_argument("--end", type=str, default=None, help="YYYY-MM-DD")
    parser.add_argument(
        "--also-shipments",
        action="store_true",
        help="Además upsert primus_shipments + analytics + open/closed",
    )
    parser.add_argument(
        "--from-oldest-open",
        action="store_true",
        help="Usar MIN(book_date) de primus_shipments_open como bookDateFrom",
    )
    args = parser.parse_args()
    date_from = date.fromisoformat(args.start) if args.start else None
    date_to = date.fromisoformat(args.end) if args.end else None
    run_sync(
        date_from=date_from,
        date_to=date_to,
        also_shipments=args.also_shipments,
        use_open_anchor=args.from_oldest_open,
    )


if __name__ == "__main__":
    main()
