"""
Sincroniza Primus Bookings / Shipments → ``primus_shipments``.

Rango: ultimos 3 dias inclusive hasta hoy (``bookDateFrom`` / ``bookDateTo``).

Ejecución manual:
  python -m services.etl.sync_primus_shipments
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

from services.api.primus_quotes import last_n_days_range
from services.api.primus_shipments import fetch_bookings
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.primus_shipments_analytics_transform import (
    refresh_primus_shipments_analytics,
)
from services.etl.primus_sales_rep import resolve_sales_rep_name
from services.etl.schema_bootstrap import ensure_primus_api_schema
from services.etl.sync_run_log import (
    PIPELINE_PRIMUS_SHIPMENTS,
    PIPELINE_PRIMUS_SHIPMENTS_ANALYTICS,
    register_etl_sync,
)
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


def _as_bool(val: object) -> bool | None:
    val = _sql_value(val)
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in ("true", "1", "y", "yes"):
        return True
    if s in ("false", "0", "n", "no"):
        return False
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


def _party_field(row: dict[str, Any], party_key: str, field: str) -> object:
    party = row.get(party_key)
    if not isinstance(party, dict):
        return None
    return party.get(field)


def _row_to_db_params(
    row: dict[str, Any],
    *,
    book_date_from: date,
    book_date_to: date,
) -> dict[str, Any] | None:
    bol_id = _as_int(row.get("BOLId"))
    if bol_id is None:
        return None

    vendor = row.get("vendor")
    vendor_dict = vendor if isinstance(vendor, dict) else {}
    tracking = row.get("trackingInformation")
    tracking_dict = tracking if isinstance(tracking, dict) else {}
    accounting = row.get("accountingInformation")
    accounting_dict = accounting if isinstance(accounting, dict) else {}

    bol_number = _sql_value(row.get("BOLNumber"))
    if bol_number is not None:
        bol_number = str(bol_number)

    return {
        "bol_id": bol_id,
        "bol_number": bol_number,
        "bol_prefix": _sql_value(row.get("BOLPrefix")),
        "bol_document_url": _sql_value(row.get("BOLDocumentURL")),
        "shipment_mode": _sql_value(row.get("shipmentMode")),
        "book_date": _as_timestamptz(tracking_dict.get("bookDate")),
        "total_weight": _as_float(row.get("totalWeight")),
        "total_pieces": _as_float(row.get("totalPieces")),
        "uom": _sql_value(row.get("UOM")),
        "shipper_name": _sql_value(_party_field(row, "shipper", "name")),
        "shipper_city": _sql_value(_party_field(row, "shipper", "city")),
        "shipper_state": _sql_value(_party_field(row, "shipper", "state")),
        "shipper_zipcode": _sql_value(_party_field(row, "shipper", "zipCode")),
        "consignee_name": _sql_value(_party_field(row, "consignee", "name")),
        "consignee_city": _sql_value(_party_field(row, "consignee", "city")),
        "consignee_state": _sql_value(_party_field(row, "consignee", "state")),
        "consignee_zipcode": _sql_value(_party_field(row, "consignee", "zipCode")),
        "vendor_name": _sql_value(vendor_dict.get("name")),
        "vendor_scac": _sql_value(vendor_dict.get("SCAC")),
        "vendor_pro": _sql_value(vendor_dict.get("PRO")),
        "vendor_cost": _as_float(vendor_dict.get("cost")),
        "vendor_quote_number": (
            None
            if _sql_value(vendor_dict.get("quoteNumber")) is None
            else str(_sql_value(vendor_dict.get("quoteNumber")))
        ),
        "last_status_internal": _sql_value(tracking_dict.get("lastStatusInternal")),
        "last_status_external": _sql_value(tracking_dict.get("lastStatusExternal")),
        "user_name": resolve_sales_rep_name(row),
        "created_from": _sql_value(row.get("createdFrom")),
        "category": _sql_value(row.get("category")),
        "invoiced": _as_bool(accounting_dict.get("invoiced")),
        "cost_quote_id": _as_int(accounting_dict.get("costQuoteId")),
        "customer_quote_number": (
            None
            if _sql_value(accounting_dict.get("customerQuoteNumber")) is None
            else str(_sql_value(accounting_dict.get("customerQuoteNumber")))
        ),
        "book_date_from": book_date_from,
        "book_date_to": book_date_to,
        "payload": dumps_jsonb(row),
    }


_UPSERT_SQL = text(
    """
    INSERT INTO staging.primus_shipment (
        bol_id, bol_number, bol_prefix, bol_document_url, shipment_mode,
        book_date, total_weight, total_pieces, uom,
        shipper_name, shipper_city, shipper_state, shipper_zipcode,
        consignee_name, consignee_city, consignee_state, consignee_zipcode,
        vendor_name, vendor_scac, vendor_pro, vendor_cost, vendor_quote_number,
        last_status_internal, last_status_external,
        user_name, created_from, category, invoiced,
        cost_quote_id, customer_quote_number,
        book_date_from, book_date_to,
        payload, synced_at, db_updated_at
    )
    VALUES (
        :bol_id, :bol_number, :bol_prefix, :bol_document_url, :shipment_mode,
        :book_date, :total_weight, :total_pieces, :uom,
        :shipper_name, :shipper_city, :shipper_state, :shipper_zipcode,
        :consignee_name, :consignee_city, :consignee_state, :consignee_zipcode,
        :vendor_name, :vendor_scac, :vendor_pro, :vendor_cost, :vendor_quote_number,
        :last_status_internal, :last_status_external,
        :user_name, :created_from, :category, :invoiced,
        :cost_quote_id, :customer_quote_number,
        :book_date_from, :book_date_to,
        CAST(:payload AS jsonb), now(), now()
    )
    ON CONFLICT (bol_id)
    DO UPDATE SET
        bol_number = EXCLUDED.bol_number,
        bol_prefix = EXCLUDED.bol_prefix,
        bol_document_url = EXCLUDED.bol_document_url,
        shipment_mode = EXCLUDED.shipment_mode,
        book_date = EXCLUDED.book_date,
        total_weight = EXCLUDED.total_weight,
        total_pieces = EXCLUDED.total_pieces,
        uom = EXCLUDED.uom,
        shipper_name = EXCLUDED.shipper_name,
        shipper_city = EXCLUDED.shipper_city,
        shipper_state = EXCLUDED.shipper_state,
        shipper_zipcode = EXCLUDED.shipper_zipcode,
        consignee_name = EXCLUDED.consignee_name,
        consignee_city = EXCLUDED.consignee_city,
        consignee_state = EXCLUDED.consignee_state,
        consignee_zipcode = EXCLUDED.consignee_zipcode,
        vendor_name = EXCLUDED.vendor_name,
        vendor_scac = EXCLUDED.vendor_scac,
        vendor_pro = EXCLUDED.vendor_pro,
        vendor_cost = EXCLUDED.vendor_cost,
        vendor_quote_number = EXCLUDED.vendor_quote_number,
        last_status_internal = EXCLUDED.last_status_internal,
        last_status_external = EXCLUDED.last_status_external,
        user_name = EXCLUDED.user_name,
        created_from = EXCLUDED.created_from,
        category = EXCLUDED.category,
        invoiced = EXCLUDED.invoiced,
        cost_quote_id = EXCLUDED.cost_quote_id,
        customer_quote_number = EXCLUDED.customer_quote_number,
        book_date_from = EXCLUDED.book_date_from,
        book_date_to = EXCLUDED.book_date_to,
        payload = EXCLUDED.payload,
        synced_at = now(),
        db_updated_at = now()
    """
)


def upsert_shipments(
    rows: list[dict[str, Any]],
    *,
    book_date_from: date,
    book_date_to: date,
) -> int:
    if not rows:
        return 0
    records: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        params = _row_to_db_params(
            row,
            book_date_from=book_date_from,
            book_date_to=book_date_to,
        )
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
            book_date_from = date.fromisoformat(date_from_s)
            book_date_to = date.fromisoformat(date_to_s)
        else:
            book_date_from = date_from
            book_date_to = date_to
            date_from_s = book_date_from.isoformat()
            date_to_s = book_date_to.isoformat()

        print("\nAsegurando esquema PostgreSQL (primus_shipments)…\n")
        ensure_primus_api_schema(engine)

        print(f"\nEXTRAYENDO SHIPMENTS Primus ({date_from_s} -> {date_to_s})…\n")
        t_api = time.perf_counter()
        bookings = fetch_bookings(book_date_from=date_from_s, book_date_to=date_to_s)
        api_elapsed = time.perf_counter() - t_api
        print(f"Shipments recibidos: {len(bookings)} ({api_elapsed:.1f}s)")

        print("\nUPSERT en primus_shipments…\n")
        t_db = time.perf_counter()
        rows = upsert_shipments(
            bookings,
            book_date_from=book_date_from,
            book_date_to=book_date_to,
        )
        db_elapsed = time.perf_counter() - t_db

        print("\nREFRESCANDO primus_shipments_analytics…\n")
        t_analytics = time.perf_counter()
        analytics_rows = refresh_primus_shipments_analytics(
            book_date_from=book_date_from,
            book_date_to=book_date_to,
        )
        analytics_elapsed = time.perf_counter() - t_analytics
        register_etl_sync(
            PIPELINE_PRIMUS_SHIPMENTS_ANALYTICS,
            status="success",
            rows_upserted=analytics_rows,
            triggered_by=triggered_by,
        )

        total_elapsed = time.perf_counter() - t0

        register_etl_sync(
            PIPELINE_PRIMUS_SHIPMENTS,
            status="success",
            rows_upserted=rows,
            triggered_by=triggered_by,
        )
        print(
            f"\nSYNC PRIMUS SHIPMENTS OK — upsert={rows}; "
            f"analytics={analytics_rows}; "
            f"API {api_elapsed:.1f}s; BD {db_elapsed:.1f}s; "
            f"analytics {analytics_elapsed:.1f}s; "
            f"total {total_elapsed:.1f}s"
        )
        return rows

    except Exception as exc:
        register_etl_sync(
            PIPELINE_PRIMUS_SHIPMENTS,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        register_etl_sync(
            PIPELINE_PRIMUS_SHIPMENTS_ANALYTICS,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    run_sync()
