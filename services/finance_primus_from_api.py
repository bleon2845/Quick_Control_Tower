"""Proyecta ``primus_shipments_open`` → DataFrame / tabla Finances ``primus``."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.etl.primus_shipments_analytics_transform import (
    normalize_linea,
    resolve_bill_to_amount,
)
from services.finance_primus_parser import (
    COL_BILLTO_AMOUNT,
    COL_CURRENT_STATUS,
    COL_MODE,
    MODE_FULL_TRUCKLOAD,
    MODE_LTL,
)

COL_BOL = "BOL#"
SOURCE_API = "api"
META_BOOK_YEAR = "_book_year"
META_BOOK_MONTH = "_book_month"
META_SOURCE = "_source"

_LOAD_OPEN_SQL = text(
    """
    SELECT
        bol_id,
        bol_number,
        shipment_mode,
        last_status_internal,
        bill_to_amount,
        book_date,
        third_party_name,
        user_name,
        payload
    FROM analytics.shipment_open
    ORDER BY bol_id
    """
)


def normalize_finance_mode(shipment_mode: Any) -> str | None:
    """API ``FTL`` / ``FULL TRUCKLOAD`` → Mode Finances ``FULL TRUCKLOAD``."""
    linea = normalize_linea(str(shipment_mode) if shipment_mode is not None else None)
    if linea == "LTL":
        return MODE_LTL
    if linea == "FTL":
        return MODE_FULL_TRUCKLOAD
    raw = str(shipment_mode or "").strip().upper()
    if raw == MODE_LTL:
        return MODE_LTL
    if raw in {MODE_FULL_TRUCKLOAD, "FTL"}:
        return MODE_FULL_TRUCKLOAD
    return raw or None


def _book_year_month(book_date: Any, *, fallback_year: int, fallback_month: int) -> tuple[int, int]:
    if isinstance(book_date, datetime):
        return book_date.year, book_date.month
    if isinstance(book_date, date):
        return book_date.year, book_date.month
    if book_date is not None:
        ts = pd.to_datetime(book_date, errors="coerce", utc=True)
        if not pd.isna(ts):
            return int(ts.year), int(ts.month)
    return int(fallback_year), int(fallback_month)


def _bill_from_open_row(row: dict[str, Any]) -> float | None:
    bill = row.get("bill_to_amount")
    if bill is not None:
        try:
            return float(bill)
        except (TypeError, ValueError):
            pass
    payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
    accounting = payload.get("accountingInformation") if isinstance(payload, dict) else {}
    if not isinstance(accounting, dict):
        accounting = {}
    invoice = accounting.get("invoiceAmount")
    quote = accounting.get("customerQuoteAmount")
    return resolve_bill_to_amount(
        invoice_amount=float(invoice) if invoice is not None else None,
        customer_quote_amount=float(quote) if quote is not None else None,
    )


def open_row_to_finance_record(
    row: dict[str, Any],
    *,
    fallback_year: int,
    fallback_month: int,
) -> dict[str, Any]:
    status = str(row.get("last_status_internal") or "").strip()
    mode = normalize_finance_mode(row.get("shipment_mode"))
    year, month = _book_year_month(
        row.get("book_date"),
        fallback_year=fallback_year,
        fallback_month=fallback_month,
    )
    bol = row.get("bol_number")
    return {
        COL_BOL: None if bol is None else str(bol),
        COL_MODE: mode,
        COL_CURRENT_STATUS: status.upper() if status else "",
        COL_BILLTO_AMOUNT: _bill_from_open_row(row),
        META_BOOK_YEAR: year,
        META_BOOK_MONTH: month,
        META_SOURCE: SOURCE_API,
        "Third Party": row.get("third_party_name"),
        "Sales Rep": row.get("user_name"),
    }


# Compat tests / callers antiguos
def analytics_row_to_finance_record(row: dict[str, Any], *, year: int, month: int) -> dict[str, Any]:
    mapped = {
        "bol_number": row.get("bol_number"),
        "shipment_mode": row.get("shipment_mode"),
        "last_status_internal": row.get("track_last_status_internal")
        or row.get("last_status_internal"),
        "bill_to_amount": row.get("bill_to_amount"),
        "book_date": row.get("track_book_date") or row.get("book_date"),
        "third_party_name": row.get("third_party_name"),
        "user_name": row.get("user_name"),
        "payload": {
            "accountingInformation": {
                "invoiceAmount": row.get("invoice_amount"),
                "customerQuoteAmount": row.get("customer_quote_amount"),
            }
        },
    }
    return open_row_to_finance_record(
        mapped, fallback_year=year, fallback_month=month
    )


def load_finance_primus_dataframe_from_open(
    *,
    eng: Engine | None = None,
    fallback_year: int | None = None,
    fallback_month: int | None = None,
    today: date | None = None,
) -> pd.DataFrame:
    """Lee todos los abiertos de ``primus_shipments_open`` en formato Finances."""
    db = eng or engine
    day = today or date.today()
    year = fallback_year if fallback_year is not None else day.year
    month = fallback_month if fallback_month is not None else day.month

    with db.connect() as conn:
        rows = conn.execute(_LOAD_OPEN_SQL).mappings().all()

    if not rows:
        return pd.DataFrame(
            columns=[COL_BOL, COL_MODE, COL_CURRENT_STATUS, COL_BILLTO_AMOUNT]
        )

    records = [
        open_row_to_finance_record(
            dict(r), fallback_year=year, fallback_month=month
        )
        for r in rows
    ]
    return pd.DataFrame(records)


def load_finance_primus_dataframe_for_month(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    today: date | None = None,
) -> pd.DataFrame:
    """
    Snapshot Finances desde abiertos (no filtra por mes de booking).

    El pipeline abierto es el que alimenta Budget Compliance; ``year``/``month``
    solo se usan como fallback de meta si falta ``book_date``.
    """
    del today  # API compatible; abiertos = snapshot actual
    return load_finance_primus_dataframe_from_open(
        eng=eng,
        fallback_year=year,
        fallback_month=month,
    )


def sync_finance_primus_from_open(
    *,
    eng: Engine | None = None,
    today: date | None = None,
) -> int:
    """
    Reemplaza filas API en Finances ``primus`` con el snapshot de
    ``primus_shipments_open`` (conserva uploads manuales sin ``_source=api``).
    """
    from services.finance_db import sync_primus_api_snapshot_from_dataframe

    day = today or date.today()
    df = load_finance_primus_dataframe_from_open(
        eng=eng,
        fallback_year=day.year,
        fallback_month=day.month,
        today=day,
    )
    return sync_primus_api_snapshot_from_dataframe(df, eng=eng)


def sync_finance_primus_for_month(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    today: date | None = None,
) -> int:
    """Actualiza Finances ``primus`` desde la tabla de abiertos (snapshot completo)."""
    del year, month
    return sync_finance_primus_from_open(eng=eng, today=today)
