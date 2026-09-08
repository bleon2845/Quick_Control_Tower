"""
Transform ``primus_shipments`` → ``primus_shipments_analytics``.

Extrae campos anidados del payload, calcula ``status`` operacional y
campos del panel Brokerage (etapa, linea, third_party, bill/cost).
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.etl.primus_sales_rep import resolve_sales_rep_name

# Operational funnel stages (Transport). English canonical; Spanish kept as legacy aliases
# until analytics rows are refreshed by ETL.
ETAPA_PENDIENTE_BOOKING = "1. Pending Booking"
ETAPA_EN_TRANSITO = "2. In Transit"
ETAPA_ENTREGADO = "3. Delivered / Ready to Invoice"
ETAPA_FACTURADO = "4. Invoiced"
ETAPA_CANCELADO = "5. Canceled (risk)"
ETAPA_SIN_CLASIFICAR = "Unclassified"

# Values historically written to primus_shipments_analytics.etapa
ETAPA_LEGACY_ALIASES: dict[str, tuple[str, ...]] = {
    ETAPA_PENDIENTE_BOOKING: ("1. Pendiente Booking",),
    ETAPA_EN_TRANSITO: ("2. En Transito",),
    ETAPA_ENTREGADO: ("3. Entregado / Por Facturar",),
    ETAPA_FACTURADO: ("4. Facturado",),
    ETAPA_CANCELADO: ("5. Cancelado (riesgo)",),
    ETAPA_SIN_CLASIFICAR: ("Sin clasificar",),
}


def etapa_match_values(etapa: str) -> tuple[str, ...]:
    """Canonical English etapa + legacy Spanish labels stored in analytics."""
    return (etapa, *ETAPA_LEGACY_ALIASES.get(etapa, ()))

ETAPA_BY_STATUS: dict[str, str] = {
    "SHIPMENT CREATED": ETAPA_PENDIENTE_BOOKING,
    "UN-DISPATCHED": ETAPA_PENDIENTE_BOOKING,
    "PICKUP DISPATCHED": ETAPA_EN_TRANSITO,
    "ETA TO SHIPPER": ETAPA_EN_TRANSITO,
    "SHIPMENT IS IN TRANSIT": ETAPA_EN_TRANSITO,
    "FREIGHT ONHAND AT DESTINATION": ETAPA_EN_TRANSITO,
    "ON HAND AT DESTINATION TERMINAL": ETAPA_EN_TRANSITO,
    "SCHEDULED FOR DELIVERY": ETAPA_EN_TRANSITO,
    "POD": ETAPA_ENTREGADO,
    "READY TO INVOICE": ETAPA_ENTREGADO,
    "INVOICED": ETAPA_FACTURADO,
    "CANCELED BY CARRIER": ETAPA_CANCELADO,
    "CANCELED": ETAPA_CANCELADO,
    "CANCELLED BY CARRIER": ETAPA_CANCELADO,
    "CANCELLED": ETAPA_CANCELADO,
}

_SELECT_WINDOW_SQL = text(
    """
    SELECT
        bol_id,
        bol_number,
        bol_document_url,
        shipment_mode,
        total_weight,
        total_pieces,
        uom,
        shipper_name,
        shipper_city,
        shipper_state,
        consignee_name,
        consignee_city,
        consignee_state,
        vendor_name,
        vendor_cost,
        user_name,
        created_from,
        category,
        book_date_from,
        book_date_to,
        payload
    FROM primus_shipments
    WHERE book_date_to >= :book_date_from
      AND book_date_from <= :book_date_to
    ORDER BY bol_id
    """
)

_SELECT_ALL_SQL = text(
    """
    SELECT
        bol_id,
        bol_number,
        bol_document_url,
        shipment_mode,
        total_weight,
        total_pieces,
        uom,
        shipper_name,
        shipper_city,
        shipper_state,
        consignee_name,
        consignee_city,
        consignee_state,
        vendor_name,
        vendor_cost,
        user_name,
        created_from,
        category,
        book_date_from,
        book_date_to,
        payload
    FROM primus_shipments
    ORDER BY bol_id
    """
)

_UPSERT_SQL = text(
    """
    INSERT INTO primus_shipments_analytics (
        bol_id,
        bol_number,
        bol_document_url,
        shipment_mode,
        total_weight,
        total_pieces,
        uom,
        shipper_name,
        shipper_city,
        shipper_state,
        consignee_name,
        consignee_city,
        consignee_state,
        vendor_name,
        vendor_cost,
        user_name,
        created_from,
        category,
        status,
        etapa,
        linea,
        third_party_name,
        lane,
        bill_to_amount,
        cost_amount,
        cost_source,
        pickup_type,
        pickup_time_from,
        pickup_time_to,
        pickup_appointment_date,
        delivery_time_from,
        delivery_time_to,
        delivery_appointment_date,
        track_book_date,
        dispatch_date,
        pickup_date_actual,
        delivery_date_actual,
        track_last_status_external,
        track_last_status_internal,
        pickup_date_estimated,
        delivery_date_estimated,
        gp_actual,
        invoiced,
        gp_estimated,
        cost_quote_id,
        invoice_paid,
        invoice_amount,
        cost_quote_amount,
        cost_quote_number,
        customer_quote_id,
        profit_usd_actual,
        profit_usd_estimated,
        customer_quote_amount,
        customer_quote_number,
        book_date_from,
        book_date_to,
        etapa_entered_at,
        db_updated_at
    )
    VALUES (
        :bol_id,
        :bol_number,
        :bol_document_url,
        :shipment_mode,
        :total_weight,
        :total_pieces,
        :uom,
        :shipper_name,
        :shipper_city,
        :shipper_state,
        :consignee_name,
        :consignee_city,
        :consignee_state,
        :vendor_name,
        :vendor_cost,
        :user_name,
        :created_from,
        :category,
        :status,
        :etapa,
        :linea,
        :third_party_name,
        :lane,
        :bill_to_amount,
        :cost_amount,
        :cost_source,
        :pickup_type,
        :pickup_time_from,
        :pickup_time_to,
        :pickup_appointment_date,
        :delivery_time_from,
        :delivery_time_to,
        :delivery_appointment_date,
        :track_book_date,
        :dispatch_date,
        :pickup_date_actual,
        :delivery_date_actual,
        :track_last_status_external,
        :track_last_status_internal,
        :pickup_date_estimated,
        :delivery_date_estimated,
        :gp_actual,
        :invoiced,
        :gp_estimated,
        :cost_quote_id,
        :invoice_paid,
        :invoice_amount,
        :cost_quote_amount,
        :cost_quote_number,
        :customer_quote_id,
        :profit_usd_actual,
        :profit_usd_estimated,
        :customer_quote_amount,
        :customer_quote_number,
        :book_date_from,
        :book_date_to,
        now(),
        now()
    )
    ON CONFLICT (bol_id)
    DO UPDATE SET
        bol_number = EXCLUDED.bol_number,
        bol_document_url = EXCLUDED.bol_document_url,
        shipment_mode = EXCLUDED.shipment_mode,
        total_weight = EXCLUDED.total_weight,
        total_pieces = EXCLUDED.total_pieces,
        uom = EXCLUDED.uom,
        shipper_name = EXCLUDED.shipper_name,
        shipper_city = EXCLUDED.shipper_city,
        shipper_state = EXCLUDED.shipper_state,
        consignee_name = EXCLUDED.consignee_name,
        consignee_city = EXCLUDED.consignee_city,
        consignee_state = EXCLUDED.consignee_state,
        vendor_name = EXCLUDED.vendor_name,
        vendor_cost = EXCLUDED.vendor_cost,
        user_name = EXCLUDED.user_name,
        created_from = EXCLUDED.created_from,
        category = EXCLUDED.category,
        status = EXCLUDED.status,
        etapa = EXCLUDED.etapa,
        linea = EXCLUDED.linea,
        third_party_name = EXCLUDED.third_party_name,
        lane = EXCLUDED.lane,
        bill_to_amount = EXCLUDED.bill_to_amount,
        cost_amount = EXCLUDED.cost_amount,
        cost_source = EXCLUDED.cost_source,
        pickup_type = EXCLUDED.pickup_type,
        pickup_time_from = EXCLUDED.pickup_time_from,
        pickup_time_to = EXCLUDED.pickup_time_to,
        pickup_appointment_date = EXCLUDED.pickup_appointment_date,
        delivery_time_from = EXCLUDED.delivery_time_from,
        delivery_time_to = EXCLUDED.delivery_time_to,
        delivery_appointment_date = EXCLUDED.delivery_appointment_date,
        track_book_date = EXCLUDED.track_book_date,
        dispatch_date = EXCLUDED.dispatch_date,
        pickup_date_actual = EXCLUDED.pickup_date_actual,
        delivery_date_actual = EXCLUDED.delivery_date_actual,
        track_last_status_external = EXCLUDED.track_last_status_external,
        track_last_status_internal = EXCLUDED.track_last_status_internal,
        pickup_date_estimated = EXCLUDED.pickup_date_estimated,
        delivery_date_estimated = EXCLUDED.delivery_date_estimated,
        gp_actual = EXCLUDED.gp_actual,
        invoiced = EXCLUDED.invoiced,
        gp_estimated = EXCLUDED.gp_estimated,
        cost_quote_id = EXCLUDED.cost_quote_id,
        invoice_paid = EXCLUDED.invoice_paid,
        invoice_amount = EXCLUDED.invoice_amount,
        cost_quote_amount = EXCLUDED.cost_quote_amount,
        cost_quote_number = EXCLUDED.cost_quote_number,
        customer_quote_id = EXCLUDED.customer_quote_id,
        profit_usd_actual = EXCLUDED.profit_usd_actual,
        profit_usd_estimated = EXCLUDED.profit_usd_estimated,
        customer_quote_amount = EXCLUDED.customer_quote_amount,
        customer_quote_number = EXCLUDED.customer_quote_number,
        book_date_from = EXCLUDED.book_date_from,
        book_date_to = EXCLUDED.book_date_to,
        etapa_entered_at = CASE
            WHEN primus_shipments_analytics.etapa IS DISTINCT FROM EXCLUDED.etapa
                THEN now()
            ELSE COALESCE(primus_shipments_analytics.etapa_entered_at, now())
        END,
        db_updated_at = now()
    """
)


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _sql_statements(sql: str) -> list[str]:
    kept: list[str] = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        kept.append(line)
    body = "\n".join(kept)
    return [s.strip() for s in body.split(";") if s.strip()]


def ensure_primus_shipments_analytics_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    scripts = (
        "064_primus_shipments_analytics.sql",
        "065_primus_shipments_analytics_brokerage.sql",
        "073_primus_etapa_entered_at.sql",
    )
    with db.begin() as conn:
        for fname in scripts:
            path = _project_root() / "scripts" / fname
            if not path.is_file():
                raise FileNotFoundError(f"Missing DDL file: {path}")
            body = path.read_text(encoding="utf-8")
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


_BUMP_SYNC_WATERMARK_SQL = text(
    """
    INSERT INTO primus_brokerage_sync_meta (id, previous_sync_at, last_sync_at)
    VALUES (1, NULL, now())
    ON CONFLICT (id) DO UPDATE SET
        previous_sync_at = primus_brokerage_sync_meta.last_sync_at,
        last_sync_at = now()
    """
)


def bump_brokerage_sync_watermark(*, eng: Engine | None = None) -> None:
    """Mark end of an analytics refresh so funnel can count stage entries since prior sync."""
    db = eng or engine
    ensure_primus_shipments_analytics_schema(db)
    with db.begin() as conn:
        conn.execute(_BUMP_SYNC_WATERMARK_SQL)


def _blank_to_none(val: object) -> object:
    if val is None:
        return None
    if isinstance(val, str) and not val.strip():
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return val


def _as_text(val: object) -> str | None:
    val = _blank_to_none(val)
    if val is None:
        return None
    return str(val)


def _as_float(val: object) -> float | None:
    val = _blank_to_none(val)
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _as_int(val: object) -> int | None:
    val = _blank_to_none(val)
    if val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _as_bool(val: object) -> bool | None:
    val = _blank_to_none(val)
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
    val = _blank_to_none(val)
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    ts = pd.to_datetime(val, errors="coerce", utc=True)
    if pd.isna(ts):
        return None
    return ts.to_pydatetime()


def _as_date(val: object) -> date | None:
    val = _blank_to_none(val)
    if val is None:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    ts = pd.to_datetime(val, errors="coerce", utc=False)
    if pd.isna(ts):
        return None
    return ts.date()


def _nested(payload: dict[str, Any], key: str) -> dict[str, Any]:
    block = payload.get(key)
    return block if isinstance(block, dict) else {}


def compute_shipment_status(
    *,
    last_status_internal: str | None,
    vendor_name: str | None,
    shipment_mode: str | None,
) -> str | None:
    """
    Reglas operacionales:
    - ``SHIPMENT IS IN TRANSIT`` → In Transit
    - ``ETA TO SHIPPER`` + (vendor FAMILY BOX TRUCK o modo <> FTL) → Pending to Pick Up
    """
    internal = (_as_text(last_status_internal) or "").strip().upper()
    vendor = (_as_text(vendor_name) or "").strip().upper()
    mode = (_as_text(shipment_mode) or "").strip().upper()

    if internal == "SHIPMENT IS IN TRANSIT":
        return "In Transit"
    if internal == "ETA TO SHIPPER":
        if vendor == "FAMILY BOX TRUCK" or (mode and mode != "FTL"):
            return "Pending to Pick Up"
    return None


def compute_etapa(last_status_internal: str | None) -> str:
    """Mapea Current Status Primus → etapa del embudo Brokerage."""
    key = (_as_text(last_status_internal) or "").strip().upper()
    if not key:
        return ETAPA_SIN_CLASIFICAR
    return ETAPA_BY_STATUS.get(key, ETAPA_SIN_CLASIFICAR)


def normalize_linea(shipment_mode: str | None) -> str:
    mode = (_as_text(shipment_mode) or "").strip().upper()
    if mode == "LTL":
        return "LTL"
    if mode in {"FULL TRUCKLOAD", "FTL"}:
        return "FTL"
    return "OTRO"


def resolve_bill_to_amount(
    *,
    invoice_amount: float | None,
    customer_quote_amount: float | None,
) -> float:
    if invoice_amount is not None and invoice_amount > 0:
        return float(invoice_amount)
    if customer_quote_amount is not None and customer_quote_amount > 0:
        return float(customer_quote_amount)
    return 0.0


def resolve_cost_amount(
    *,
    vendor_cost: float | None,
    cost_quote_amount: float | None,
) -> tuple[float | None, str | None]:
    """Cascada: Booking real (vendor) → estimado (cost quote)."""
    if vendor_cost is not None and vendor_cost > 0:
        return float(vendor_cost), "Booking Real"
    if cost_quote_amount is not None and cost_quote_amount > 0:
        return float(cost_quote_amount), "Estimado"
    return None, None


def build_lane(shipper_state: str | None, consignee_state: str | None) -> str | None:
    origin = (_as_text(shipper_state) or "").strip().upper()
    dest = (_as_text(consignee_state) or "").strip().upper()
    if not origin and not dest:
        return None
    return f"{origin or '—'} - {dest or '—'}"


def _row_to_analytics_params(row: dict[str, Any]) -> dict[str, Any] | None:
    bol_id = _as_int(row.get("bol_id"))
    if bol_id is None:
        return None

    payload = row.get("payload")
    payload_dict = payload if isinstance(payload, dict) else {}

    pickup = _nested(payload_dict, "pickupInformation")
    delivery = _nested(payload_dict, "deliveryInformation")
    tracking = _nested(payload_dict, "trackingInformation")
    accounting = _nested(payload_dict, "accountingInformation")
    third_party = _nested(payload_dict, "thirdParty")

    vendor_name = _as_text(row.get("vendor_name"))
    shipment_mode = _as_text(row.get("shipment_mode"))
    shipper_name = _as_text(row.get("shipper_name"))
    shipper_state = _as_text(row.get("shipper_state"))
    consignee_state = _as_text(row.get("consignee_state"))
    track_last_status_internal = _as_text(tracking.get("lastStatusInternal"))

    status = compute_shipment_status(
        last_status_internal=track_last_status_internal,
        vendor_name=vendor_name,
        shipment_mode=shipment_mode,
    )
    etapa = compute_etapa(track_last_status_internal)
    linea = normalize_linea(shipment_mode)

    invoice_amount = _as_float(accounting.get("invoiceAmount"))
    customer_quote_amount = _as_float(accounting.get("customerQuoteAmount"))
    cost_quote_amount = _as_float(accounting.get("costQuoteAmount"))
    vendor_cost = _as_float(row.get("vendor_cost"))
    bill_to_amount = resolve_bill_to_amount(
        invoice_amount=invoice_amount,
        customer_quote_amount=customer_quote_amount,
    )
    cost_amount, cost_source = resolve_cost_amount(
        vendor_cost=vendor_cost,
        cost_quote_amount=cost_quote_amount,
    )

    third_party_name = _as_text(third_party.get("name")) or shipper_name

    customer_quote_number = accounting.get("customerQuoteNumber")
    if customer_quote_number is not None:
        customer_quote_number = str(customer_quote_number)

    return {
        "bol_id": bol_id,
        "bol_number": _as_text(row.get("bol_number")),
        "bol_document_url": _as_text(row.get("bol_document_url")),
        "shipment_mode": shipment_mode,
        "total_weight": _as_float(row.get("total_weight")),
        "total_pieces": _as_float(row.get("total_pieces")),
        "uom": _as_text(row.get("uom")),
        "shipper_name": shipper_name,
        "shipper_city": _as_text(row.get("shipper_city")),
        "shipper_state": shipper_state,
        "consignee_name": _as_text(row.get("consignee_name")),
        "consignee_city": _as_text(row.get("consignee_city")),
        "consignee_state": consignee_state,
        "vendor_name": vendor_name,
        "vendor_cost": vendor_cost,
        "user_name": resolve_sales_rep_name(
            payload_dict,
            fallback=row.get("user_name"),
        ),
        "created_from": _as_text(row.get("created_from")),
        "category": _as_text(row.get("category")),
        "status": status,
        "etapa": etapa,
        "linea": linea,
        "third_party_name": third_party_name,
        "lane": build_lane(shipper_state, consignee_state),
        "bill_to_amount": bill_to_amount,
        "cost_amount": cost_amount,
        "cost_source": cost_source,
        "pickup_type": _as_text(pickup.get("type")),
        "pickup_time_from": _as_text(pickup.get("timeFrom")),
        "pickup_time_to": _as_text(pickup.get("timeTo")),
        "pickup_appointment_date": _as_text(pickup.get("appointmentDate")),
        "delivery_time_from": _as_text(delivery.get("timeFrom")),
        "delivery_time_to": _as_text(delivery.get("timeTo")),
        "delivery_appointment_date": _as_text(delivery.get("appointmentDate")),
        "track_book_date": _as_timestamptz(tracking.get("bookDate")),
        "dispatch_date": _as_timestamptz(tracking.get("dispatchDate")),
        "pickup_date_actual": _as_timestamptz(tracking.get("pickupDateActual")),
        "delivery_date_actual": _as_timestamptz(tracking.get("deliveryDateActual")),
        "track_last_status_external": _as_text(tracking.get("lastStatusExternal")),
        "track_last_status_internal": track_last_status_internal,
        "pickup_date_estimated": _as_date(tracking.get("pickupDateEstimated")),
        "delivery_date_estimated": _as_date(tracking.get("deliveryDateEstimated")),
        "gp_actual": _as_float(accounting.get("GPActual")),
        "invoiced": _as_bool(accounting.get("invoiced")),
        "gp_estimated": _as_float(accounting.get("GPEstimated")),
        "cost_quote_id": _as_int(accounting.get("costQuoteId")),
        "invoice_paid": _as_bool(accounting.get("invoicePaid")),
        "invoice_amount": invoice_amount,
        "cost_quote_amount": cost_quote_amount,
        "cost_quote_number": _as_int(accounting.get("costQuoteNumber")),
        "customer_quote_id": _as_int(accounting.get("customerQuoteId")),
        "profit_usd_actual": _as_float(accounting.get("profitUSDActual")),
        "profit_usd_estimated": _as_float(accounting.get("profitUSDEstimated")),
        "customer_quote_amount": customer_quote_amount,
        "customer_quote_number": customer_quote_number,
        "book_date_from": row.get("book_date_from"),
        "book_date_to": row.get("book_date_to"),
    }


def _upsert_analytics_rows(rows: list[dict[str, Any]], *, eng: Engine) -> int:
    if not rows:
        return 0
    n = 0
    with eng.begin() as conn:
        for row in rows:
            params = _row_to_analytics_params(row)
            if params is None:
                continue
            conn.execute(_UPSERT_SQL, params)
            n += 1
    return n


def refresh_primus_shipments_analytics(
    *,
    book_date_from: date,
    book_date_to: date,
    eng: Engine | None = None,
) -> int:
    """Upsert analytics para shipments sincronizados en la ventana de fechas."""
    db = eng or engine
    ensure_primus_shipments_analytics_schema(db)

    with db.connect() as conn:
        result = conn.execute(
            _SELECT_WINDOW_SQL,
            {
                "book_date_from": book_date_from,
                "book_date_to": book_date_to,
            },
        )
        rows = [dict(r) for r in result.mappings()]

    n = _upsert_analytics_rows(rows, eng=db)
    bump_brokerage_sync_watermark(eng=db)
    return n


def refresh_all_primus_shipments_analytics(*, eng: Engine | None = None) -> int:
    """Reprocesa toda ``primus_shipments`` → analytics (p. ej. tras enriquecer columnas)."""
    db = eng or engine
    ensure_primus_shipments_analytics_schema(db)
    with db.connect() as conn:
        result = conn.execute(_SELECT_ALL_SQL)
        rows = [dict(r) for r in result.mappings()]
    n = _upsert_analytics_rows(rows, eng=db)
    bump_brokerage_sync_watermark(eng=db)
    return n
