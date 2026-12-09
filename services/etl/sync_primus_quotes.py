"""
Sincroniza Primus Cost Quotes → ``primus_quotes``.

Rango: ultimos 3 dias inclusive hasta hoy (``dateFrom`` / ``dateTo``).

Ejecución manual:
  python -m services.etl.sync_primus_quotes
"""

from __future__ import annotations

import time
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

from services.api.primus_quotes import fetch_cost_quotes, last_n_days_range
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.schema_bootstrap import ensure_primus_api_schema
from services.etl.sync_run_log import PIPELINE_PRIMUS_QUOTES, register_etl_sync
from services.primus_config import PRIMUS_SYNC_LOOKBACK_DAYS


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


def _as_date(val: object) -> date | None:
    val = _sql_value(val)
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    ts = pd.to_datetime(val, errors="coerce", utc=False)
    if pd.isna(ts):
        return None
    return ts.date()


def _row_to_db_params(
    row: dict[str, Any],
    *,
    date_from: date,
    date_to: date,
) -> dict[str, Any] | None:
    cost_quote_id = _as_int(row.get("costQuoteId"))
    if cost_quote_id is None:
        return None

    vendor = row.get("vendorInformation")
    vendor_dict = vendor if isinstance(vendor, dict) else {}

    return {
        "cost_quote_id": cost_quote_id,
        "customer_quote_id": _as_int(row.get("customerQuoteId")),
        "quote_number": _sql_value(row.get("quoteNumber")),
        "quote_date": _as_date(row.get("date")),
        "total": _as_float(row.get("total")),
        "origin_zipcode": _sql_value(row.get("originZipcode")),
        "destination_zipcode": _sql_value(row.get("destinationZipcode")),
        "total_pieces": (
            None
            if _sql_value(row.get("totalPieces")) is None
            else str(_sql_value(row.get("totalPieces")))
        ),
        "total_weight": _as_float(row.get("totalWeight")),
        "uom": _sql_value(row.get("UOM")),
        "vendor_name": _sql_value(vendor_dict.get("name")),
        "vendor_scac": _sql_value(vendor_dict.get("SCAC")),
        "vendor_service_level": _sql_value(vendor_dict.get("serviceLevel")),
        "vendor_rate_type": _sql_value(vendor_dict.get("rateType")),
        "vendor_transit_days": (
            None
            if _sql_value(vendor_dict.get("transitDays")) is None
            else str(_sql_value(vendor_dict.get("transitDays")))
        ),
        "quote_url": _sql_value(row.get("url")),
        "date_from": date_from,
        "date_to": date_to,
        "payload": dumps_jsonb(row),
    }


_UPSERT_SQL = text(
    """
    INSERT INTO staging.primus_quote (
        cost_quote_id, customer_quote_id, quote_number, quote_date, total,
        origin_zipcode, destination_zipcode, total_pieces, total_weight, uom,
        vendor_name, vendor_scac, vendor_service_level, vendor_rate_type,
        vendor_transit_days, quote_url, date_from, date_to,
        payload, synced_at, db_updated_at
    )
    VALUES (
        :cost_quote_id, :customer_quote_id, :quote_number, :quote_date, :total,
        :origin_zipcode, :destination_zipcode, :total_pieces, :total_weight, :uom,
        :vendor_name, :vendor_scac, :vendor_service_level, :vendor_rate_type,
        :vendor_transit_days, :quote_url, :date_from, :date_to,
        CAST(:payload AS jsonb), now(), now()
    )
    ON CONFLICT (cost_quote_id)
    DO UPDATE SET
        customer_quote_id = EXCLUDED.customer_quote_id,
        quote_number = EXCLUDED.quote_number,
        quote_date = EXCLUDED.quote_date,
        total = EXCLUDED.total,
        origin_zipcode = EXCLUDED.origin_zipcode,
        destination_zipcode = EXCLUDED.destination_zipcode,
        total_pieces = EXCLUDED.total_pieces,
        total_weight = EXCLUDED.total_weight,
        uom = EXCLUDED.uom,
        vendor_name = EXCLUDED.vendor_name,
        vendor_scac = EXCLUDED.vendor_scac,
        vendor_service_level = EXCLUDED.vendor_service_level,
        vendor_rate_type = EXCLUDED.vendor_rate_type,
        vendor_transit_days = EXCLUDED.vendor_transit_days,
        quote_url = EXCLUDED.quote_url,
        date_from = EXCLUDED.date_from,
        date_to = EXCLUDED.date_to,
        payload = EXCLUDED.payload,
        synced_at = now(),
        db_updated_at = now()
    """
)


def upsert_quotes(
    rows: list[dict[str, Any]],
    *,
    date_from: date,
    date_to: date,
) -> int:
    if not rows:
        return 0
    records: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        params = _row_to_db_params(row, date_from=date_from, date_to=date_to)
        if params is None:
            continue
        records.append(params)
    if not records:
        return 0
    from services.finance_analytics_persist import bulk_execute_records

    with engine.begin() as conn:
        bulk_execute_records(conn, _UPSERT_SQL, records, batch_size=200)
    return len(records)


def run_sync(
    *,
    triggered_by: str = "manual",
    date_from: date | None = None,
    date_to: date | None = None,
) -> int:
    try:
        t0 = time.perf_counter()
        if date_from is None or date_to is None:
            date_from_s, date_to_s = last_n_days_range(days=PRIMUS_SYNC_LOOKBACK_DAYS)
            date_from = date.fromisoformat(date_from_s)
            date_to = date.fromisoformat(date_to_s)
        else:
            date_from_s = date_from.isoformat()
            date_to_s = date_to.isoformat()

        print("\nAsegurando esquema PostgreSQL (primus_quotes)…\n")
        ensure_primus_api_schema(engine)

        print(f"\nEXTRAYENDO QUOTES Primus ({date_from_s} -> {date_to_s})…\n")
        t_api = time.perf_counter()
        quotes = fetch_cost_quotes(date_from=date_from_s, date_to=date_to_s)
        api_elapsed = time.perf_counter() - t_api
        print(f"Quotes recibidos: {len(quotes)} ({api_elapsed:.1f}s)")

        print("\nUPSERT en primus_quotes…\n")
        t_db = time.perf_counter()
        rows = upsert_quotes(quotes, date_from=date_from, date_to=date_to)
        db_elapsed = time.perf_counter() - t_db
        total_elapsed = time.perf_counter() - t0

        register_etl_sync(
            PIPELINE_PRIMUS_QUOTES,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
        )
        print(
            f"\nSYNC PRIMUS QUOTES OK — upsert={rows}; "
            f"API {api_elapsed:.1f}s; BD {db_elapsed:.1f}s; "
            f"total {total_elapsed:.1f}s"
        )
        return rows

    except Exception as exc:
        register_etl_sync(
            PIPELINE_PRIMUS_QUOTES,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    import os

    run_sync(triggered_by=os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual")
