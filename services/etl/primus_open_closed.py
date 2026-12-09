"""
Partición Primus open / closed por ``lastStatusInternal``.

- ``primus_shipments_closed``: INVOICED, CANCELED, CANCELED BY CARRIER (no se persiguen).
- ``primus_shipments_open``: resto; ``MIN(book_date)`` define el ``bookDateFrom`` del sync diario.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.primus_sales_rep import resolve_sales_rep_name
from services.finance_analytics_persist import bulk_execute_records

TERMINAL_STATUSES = frozenset(
    {
        "INVOICED",
        "CANCELED",
        "CANCELED BY CARRIER",
        "CANCELLED",  # ortografía alternativa por si la API la envía
        "CANCELLED BY CARRIER",
    }
)

_UPSERT_OPEN_SQL = text(
    """
    INSERT INTO analytics.shipment_open (
        bol_id, bol_number, shipment_mode,
        last_status_internal, last_status_external, bill_to_amount,
        book_date, user_name, third_party_name, payload,
        synced_at, db_updated_at
    )
    VALUES (
        :bol_id, :bol_number, :shipment_mode,
        :last_status_internal, :last_status_external, :bill_to_amount,
        :book_date, :user_name, :third_party_name, CAST(:payload AS jsonb),
        now(), now()
    )
    ON CONFLICT (bol_id) DO UPDATE SET
        bol_number = EXCLUDED.bol_number,
        shipment_mode = EXCLUDED.shipment_mode,
        last_status_internal = EXCLUDED.last_status_internal,
        last_status_external = EXCLUDED.last_status_external,
        bill_to_amount = EXCLUDED.bill_to_amount,
        book_date = EXCLUDED.book_date,
        user_name = EXCLUDED.user_name,
        third_party_name = EXCLUDED.third_party_name,
        payload = EXCLUDED.payload,
        synced_at = now(),
        db_updated_at = now()
    """
)

_UPSERT_CLOSED_SQL = text(
    """
    INSERT INTO analytics.shipment_closed (
        bol_id, bol_number, shipment_mode, closed_status,
        last_status_internal, last_status_external, bill_to_amount,
        book_date, user_name, third_party_name, payload,
        closed_at, synced_at, db_updated_at
    )
    VALUES (
        :bol_id, :bol_number, :shipment_mode, :closed_status,
        :last_status_internal, :last_status_external, :bill_to_amount,
        :book_date, :user_name, :third_party_name, CAST(:payload AS jsonb),
        now(), now(), now()
    )
    ON CONFLICT (bol_id) DO UPDATE SET
        bol_number = EXCLUDED.bol_number,
        shipment_mode = EXCLUDED.shipment_mode,
        closed_status = EXCLUDED.closed_status,
        last_status_internal = EXCLUDED.last_status_internal,
        last_status_external = EXCLUDED.last_status_external,
        bill_to_amount = EXCLUDED.bill_to_amount,
        book_date = EXCLUDED.book_date,
        user_name = EXCLUDED.user_name,
        third_party_name = EXCLUDED.third_party_name,
        payload = EXCLUDED.payload,
        synced_at = now(),
        db_updated_at = now()
    """
)

_DELETE_OPEN_SQL = text("DELETE FROM analytics.shipment_open WHERE bol_id = :bol_id")

_MIN_OPEN_BOOK_SQL = text(
    """
    SELECT MIN(book_date)::date
    FROM analytics.shipment_open
    WHERE book_date IS NOT NULL
    """
)

_LOAD_CLOSED_IDS_SQL = text("SELECT bol_id FROM analytics.shipment_closed")

_COUNT_OPEN_SQL = text("SELECT COUNT(*)::bigint FROM analytics.shipment_open")

_LOAD_SHIPMENT_PAYLOADS_SQL = text(
    """
    SELECT payload
    FROM staging.primus_shipment
    WHERE payload IS NOT NULL
    ORDER BY bol_id
    """
)


def normalize_status(value: Any) -> str:
    return " ".join(str(value or "").strip().upper().split())


def is_terminal_status(value: Any) -> bool:
    return normalize_status(value) in TERMINAL_STATUSES


def canonical_closed_status(value: Any) -> str:
    """Normaliza variantes CANCELLED* → CANCELED*."""
    status = normalize_status(value)
    if status == "CANCELLED":
        return "CANCELED"
    if status == "CANCELLED BY CARRIER":
        return "CANCELED BY CARRIER"
    return status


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


def booking_to_partition_params(row: dict[str, Any]) -> dict[str, Any] | None:
    bol_id = _as_int(row.get("BOLId"))
    if bol_id is None:
        return None
    tracking = _nested(row, "trackingInformation")
    accounting = _nested(row, "accountingInformation")
    third_party = _nested(row, "thirdParty")
    invoice_amount = _as_float(accounting.get("invoiceAmount"))
    customer_quote_amount = _as_float(accounting.get("customerQuoteAmount"))
    bill_to = invoice_amount if invoice_amount and invoice_amount > 0 else customer_quote_amount
    status = normalize_status(tracking.get("lastStatusInternal"))
    bol_number = _sql_value(row.get("BOLNumber"))
    if bol_number is not None:
        bol_number = str(bol_number)
    return {
        "bol_id": bol_id,
        "bol_number": bol_number,
        "shipment_mode": _sql_value(row.get("shipmentMode")),
        "last_status_internal": status or None,
        "last_status_external": _sql_value(tracking.get("lastStatusExternal")),
        "bill_to_amount": bill_to,
        "book_date": _as_timestamptz(tracking.get("bookDate")),
        "user_name": resolve_sales_rep_name(row),
        "third_party_name": _sql_value(third_party.get("name")),
        "payload": dumps_jsonb(row),
        "closed_status": canonical_closed_status(status) if status else None,
    }


def load_closed_bol_ids(*, eng: Engine | None = None) -> set[int]:
    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(_LOAD_CLOSED_IDS_SQL).fetchall()
    return {int(r[0]) for r in rows if r[0] is not None}


def get_oldest_open_book_date(*, eng: Engine | None = None) -> date | None:
    """Fecha del abierto más antiguo; ``None`` si la tabla open está vacía."""
    db = eng or engine
    with db.connect() as conn:
        value = conn.execute(_MIN_OPEN_BOOK_SQL).scalar()
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


DEFAULT_OPEN_SYNC_FALLBACK_DAYS = 90


def resolve_open_sync_date_from(
    *,
    today: date | None = None,
    fallback_days: int | None = None,
    eng: Engine | None = None,
) -> date:
    """
    ``bookDateFrom`` del sync diario = MIN(book_date) de abiertos.

    Si no hay abiertos (bootstrap), usa lookback ``fallback_days`` desde hoy.
    """
    day = today or date.today()
    oldest = get_oldest_open_book_date(eng=eng)
    if oldest is not None:
        return oldest
    if fallback_days is None:
        try:
            from services.primus_config import PRIMUS_OPEN_SYNC_FALLBACK_DAYS

            days = PRIMUS_OPEN_SYNC_FALLBACK_DAYS
        except Exception:
            days = DEFAULT_OPEN_SYNC_FALLBACK_DAYS
    else:
        days = fallback_days
    if days < 1:
        days = 1
    return day - timedelta(days=days - 1)


def apply_open_closed_partition(
    bookings: list[dict[str, Any]],
    *,
    eng: Engine | None = None,
) -> dict[str, int]:
    """
    Clasifica filas API en open/closed.

    - Si ``bol_id`` ya está en closed → se omite (no se persigue).
    - Si status terminal → upsert closed + delete open.
    - Si abierto → upsert open.
    """
    db = eng or engine
    closed_ids = load_closed_bol_ids(eng=db)
    open_rows: list[dict[str, Any]] = []
    closed_rows: list[dict[str, Any]] = []
    skipped_closed = 0
    for raw in bookings:
        if not isinstance(raw, dict):
            continue
        params = booking_to_partition_params(raw)
        if params is None:
            continue
        bol_id = int(params["bol_id"])
        if bol_id in closed_ids:
            skipped_closed += 1
            continue
        status = params.get("last_status_internal") or ""
        if is_terminal_status(status):
            closed_rows.append(params)
            closed_ids.add(bol_id)
        else:
            open_rows.append(params)

    moved_to_closed = 0
    with db.begin() as conn:
        if open_rows:
            bulk_execute_records(conn, _UPSERT_OPEN_SQL, open_rows, batch_size=200)
        if closed_rows:
            bulk_execute_records(conn, _UPSERT_CLOSED_SQL, closed_rows, batch_size=200)
            for row in closed_rows:
                conn.execute(_DELETE_OPEN_SQL, {"bol_id": row["bol_id"]})
            moved_to_closed = len(closed_rows)

    return {
        "open_upserted": len(open_rows),
        "closed_upserted": moved_to_closed,
        "skipped_already_closed": skipped_closed,
    }


def seed_open_closed_from_shipments(*, eng: Engine | None = None) -> dict[str, int]:
    """
    Si ``primus_shipments_open`` está vacía, clasifica payloads ya en
    ``primus_shipments`` para fijar el ancla MIN(book_date) sin re-llamar toda la API.
    """
    db = eng or engine
    with db.connect() as conn:
        open_count = int(conn.execute(_COUNT_OPEN_SQL).scalar() or 0)
        if open_count > 0:
            return {"seeded": 0, "open_existing": open_count}
        rows = conn.execute(_LOAD_SHIPMENT_PAYLOADS_SQL).fetchall()

    bookings: list[dict[str, Any]] = []
    for (payload,) in rows:
        if isinstance(payload, dict):
            bookings.append(payload)
    if not bookings:
        return {"seeded": 0, "open_existing": 0}
    stats = apply_open_closed_partition(bookings, eng=db)
    return {
        "seeded": len(bookings),
        "open_upserted": stats["open_upserted"],
        "closed_upserted": stats["closed_upserted"],
    }


def bookings_excluding_closed_ids(
    bookings: list[dict[str, Any]],
    closed_ids: set[int],
) -> list[dict[str, Any]]:
    """Excluye BOLs ya finalizados (no se persiguen). Incluye los que cierran en este batch."""
    out: list[dict[str, Any]] = []
    for raw in bookings:
        if not isinstance(raw, dict):
            continue
        bol_id = _as_int(raw.get("BOLId"))
        if bol_id is None:
            continue
        if bol_id in closed_ids:
            continue
        out.append(raw)
    return out
