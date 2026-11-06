"""Órdenes de Landers para Fullfilment. La liquidación usa solo Mintsoft."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text

_ORDERS_SQL = text(
    """
    SELECT upper(trim(client_short_name)) AS client_name,
           order_id,
           order_item_id,
           order_number,
           order_date,
           despatch_date,
           firstname,
           company_name,
           channel_name,
           order_status_name,
           item_sku,
           item_quantity,
           NULLIF(btrim(row_payload->>'NUMBEROFPARCELS'), '') AS parcels,
           NULLIF(btrim(row_payload->>'ADDRESS1'), '') AS address1,
           NULLIF(btrim(row_payload->>'ADDRESS2'), '') AS address2,
           NULLIF(btrim(town), '') AS town,
           NULLIF(btrim(postcode), '') AS postcode,
           NULLIF(btrim(row_payload->>'COUNTRY_NAME'), '') AS country
    FROM mintsoft_orders_list
    WHERE upper(trim(coalesce(client_short_name, ''))) = 'LANDERS'
      AND upper(trim(coalesce(order_status_name, ''))) = 'DESPATCHED'
      AND upper(trim(coalesce(row_payload->>'RECIPIENTTYPE_NAME', ''))) = 'B2C'
      AND despatch_date IS NOT NULL
      AND (despatch_date AT TIME ZONE 'America/Bogota')::date BETWEEN :start AND :end
    ORDER BY despatch_date, order_id, order_item_id
    """
)


def month_last_day(year: int, month: int) -> date:
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)


def format_address(
    address1: str | None,
    address2: str | None,
    town: str | None,
    postcode: str | None,
    country: str | None,
) -> str | None:
    """Calle, ciudad y país en una sola línea."""
    street = ", ".join(_clean(part) for part in (address1, address2) if _clean(part))
    locality = " ".join(_clean(part) for part in (town, postcode) if _clean(part))
    parts = [part for part in (street, locality, _clean(country)) if part]
    return ", ".join(parts) or None


def load_fulfillment_orders(conn: Any, *, year: int, month: int) -> dict[str, list[dict[str, Any]]]:
    """Líneas B2C despachadas de Landers y los registros que alimentan el Summary."""
    from sqlalchemy.exc import ProgrammingError

    start = date(year, month, 1)
    end = month_last_day(year, month)
    try:
        rows = conn.execute(_ORDERS_SQL, {"start": start, "end": end}).mappings()
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            return {"orders": [], "records": []}
        raise
    orders: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    for row in rows:
        orders.append(_order_row(row))
        records.append(
            {
                "client_name": row["client_name"],
                "order_id": int(row["order_id"]),
                "despatch": row["despatch_date"],
                "quantity": row["item_quantity"],
            }
        )
    return {"orders": orders, "records": records}


def fulfillment_visible_for_client(client: str | None) -> bool:
    """Fullfilment de esta liquidación es solo Landers. All también lo muestra."""
    selected = (client or "").strip()
    if not selected or selected.lower() == "all":
        return True
    return selected.upper() == "LANDERS"


def _order_row(row: Any) -> dict[str, Any]:
    order_id = int(row["order_id"])
    item_id = int(row["order_item_id"] or 0)
    return {
        "id": f"{order_id}-{item_id}",
        "client": _clean(row["client_name"]),
        "orderId": order_id,
        "orderNumber": _clean(row["order_number"]),
        "orderDate": _iso(row["order_date"]),
        "despatchDate": _iso(row["despatch_date"]),
        "firstName": _clean(row["firstname"]),
        "companyName": _clean(row["company_name"]),
        "address": format_address(
            row["address1"], row["address2"], row["town"], row["postcode"], row["country"]
        ),
        "channel": _clean(row["channel_name"]),
        "orderStatus": _clean(row["order_status_name"]),
        "pallets": _number(row["parcels"]),
        "sku": _clean(row["item_sku"]),
        "qty": _number(row["item_quantity"]),
        "status": "Invoiced",
    }


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text_value = str(value).strip()
    return text_value or None


def _number(value: Any) -> float | None:
    if value is None:
        return None
    number = Decimal(str(value).strip())
    if number == number.to_integral():
        return float(int(number))
    return float(number)


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    return value.isoformat()
