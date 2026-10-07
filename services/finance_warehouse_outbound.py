"""Warehouse Outbound billing from Mintsoft order NumberOfParcels."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_warehouse_io import coerce_number, month_bounds, round_pallets
from services.finance_warehouse_schema import ensure_warehouse_billing_schema
from services.finance_warehouse_tariff import load_warehouse_tariff_df, outbound_pallet_fee_for_client

OUTBOUND_REPORT_COLUMNS: tuple[str, ...] = (
    "Client",
    "Order",
    "SKU",
    "Description",
    "Qty Units",
    "NumberOfParcels",
    "Qty Pallets",
    "Fee",
    "Amount",
    "Despatch Date",
    "Status",
)


def _client_filter(client_key: str | None) -> tuple[bool, str]:
    key = str(client_key or "All").strip()
    if not key or key.lower() == "all":
        return True, ""
    return False, key.upper()


def _fmt_number(value: Any) -> str:
    number = coerce_number(value)
    if number is None:
        return ""
    if abs(number - round(number)) < 1e-9:
        return f"{int(round(number)):,}"
    return f"{number:,.4f}".rstrip("0").rstrip(".")


def _fmt_pallets(value: Any) -> str:
    number = round_pallets(value)
    if number is None:
        return ""
    return f"{number:,.1f}"


def _order_key(row: pd.Series | dict[str, Any]) -> tuple[str, str]:
    client = str(row.get("client_shortname") or "").strip().upper()
    order_id = row.get("order_id")
    if order_id is not None and not pd.isna(order_id):
        return client, str(int(order_id))
    return client, str(row.get("order_number") or "").strip().upper()


def outbound_fees_by_client(tariff: pd.DataFrame) -> dict[str, float | None]:
    if tariff is None or tariff.empty:
        return {}
    fees: dict[str, float | None] = {}
    for client in tariff["client_key"].astype(str).str.upper().unique():
        fees[client] = outbound_pallet_fee_for_client(tariff, client_key=client)
    return fees


def compute_outbound_lines(
    orders_df: pd.DataFrame,
    *,
    fees_by_client: dict[str, float | None] | None = None,
    fee: float | None = None,
) -> pd.DataFrame:
    empty_cols = list(OUTBOUND_REPORT_COLUMNS) + ["_qty_pallets", "_amount", "highlightMissingParcels"]
    if orders_df is None or orders_df.empty:
        return pd.DataFrame(columns=empty_cols)

    ordered = orders_df.copy()
    sort_cols = [c for c in ("client_shortname", "order_id", "order_number", "item_sku") if c in ordered.columns]
    if sort_cols:
        ordered = ordered.sort_values(by=sort_cols, kind="stable")

    billed_orders: set[tuple[str, str]] = set()
    rows: list[dict[str, Any]] = []
    for _, order in ordered.iterrows():
        sku = str(order.get("item_sku") or order.get("sku") or "").strip()
        parcels = coerce_number(order.get("number_of_parcels"))
        client_name = str(order.get("client_shortname") or "").strip()
        client_key = client_name.upper()
        client_fee = fee
        if fees_by_client is not None:
            client_fee = fees_by_client.get(client_key)

        despatch = order.get("despatch_date")
        despatch_label = ""
        if despatch is not None and not pd.isna(despatch):
            ts = pd.to_datetime(despatch, errors="coerce")
            despatch_label = "" if pd.isna(ts) else ts.strftime("%Y-%m-%d")

        key = _order_key(order)
        first_line = key not in billed_orders
        if first_line:
            billed_orders.add(key)

        qty_pallets: float | None = 0.0
        display_parcels: float | None = None
        if first_line:
            display_parcels = round_pallets(parcels) if parcels is not None else None
            qty_pallets = display_parcels

        missing_parcels = first_line and (display_parcels is None)
        status = "OK"
        amount: float | None = None
        if first_line and not sku:
            status = "MISSING SKU"
        elif missing_parcels:
            status = "MISSING PARCELS"
        elif first_line and client_fee is None:
            status = "MISSING TARIFF"
        elif first_line:
            amount = round(float(qty_pallets or 0.0) * float(client_fee), 2)

        rows.append(
            {
                "Client": client_name,
                "Order": str(order.get("order_number") or order.get("order_id") or ""),
                "SKU": sku,
                "Description": str(order.get("item_name") or "").strip(),
                "Qty Units": coerce_number(order.get("item_quantity")) or 0.0,
                "NumberOfParcels": display_parcels,
                "Qty Pallets": qty_pallets,
                "Fee": client_fee,
                "Amount": amount,
                "Despatch Date": despatch_label,
                "Status": status,
                "_qty_pallets": qty_pallets or 0.0,
                "_amount": amount or 0.0,
                "highlightMissingParcels": missing_parcels,
            }
        )
    return pd.DataFrame(rows)


def outbound_report_for_display(report: pd.DataFrame) -> pd.DataFrame:
    cols = list(OUTBOUND_REPORT_COLUMNS) + ["highlightMissingParcels"]
    if report.empty:
        return pd.DataFrame(columns=cols)
    display = report.loc[:, [c for c in cols if c in report.columns]].copy()
    if "Qty Units" in display.columns:
        display["Qty Units"] = display["Qty Units"].map(_fmt_number)
    for col in ("NumberOfParcels", "Qty Pallets"):
        if col in display.columns:
            display[col] = display[col].map(_fmt_pallets)
    for col in ("Fee", "Amount"):
        if col in display.columns:
            display[col] = display[col].map(_fmt_number)
    return display.fillna("")


def load_outbound_orders_df(
    year: int,
    month: int,
    *,
    through_month: int | None = None,
    client_key: str | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    db = eng or engine
    start, _ = month_bounds(year, month)
    end_month = through_month or month
    _, end = month_bounds(year, end_month)
    all_clients, client = _client_filter(client_key)
    sql = text(
        """
        SELECT
            a.client_shortname,
            a.order_id,
            a.order_number,
            a.order_item_id,
            a.item_sku,
            a.item_quantity,
            a.despatch_date,
            a.order_status_name,
            a.analytics_row->>'NUMBEROFPARCELS' AS number_of_parcels,
            COALESCE(
                NULLIF(btrim(a.analytics_row->>'ITEM_NAME'), ''),
                NULLIF(btrim(a.analytics_row->>'PRODUCTNAME'), ''),
                NULLIF(btrim(a.analytics_row->>'NAME'), ''),
                ''
            ) AS item_name
        FROM mintsoft_orders_analytics AS a
        WHERE a.despatch_date >= :start_at
          AND a.despatch_date < :end_at
          AND UPPER(TRIM(COALESCE(a.order_status_name, ''))) = 'DESPATCHED'
          AND (
            CAST(:all_clients AS boolean) = true
            OR UPPER(TRIM(COALESCE(a.client_shortname, ''))) = :client
          )
        ORDER BY a.client_shortname, a.despatch_date, a.order_number, a.item_sku
        """
    )
    try:
        with db.connect() as conn:
            return pd.read_sql(
                sql,
                conn,
                params={
                    "start_at": start,
                    "end_at": end,
                    "all_clients": all_clients,
                    "client": client,
                },
            )
    except Exception:
        return pd.DataFrame()


def build_outbound_report(
    year: int,
    month: int,
    *,
    client_key: str | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    ensure_warehouse_billing_schema(eng)
    tariff = load_warehouse_tariff_df(eng=eng)
    orders = load_outbound_orders_df(year, month, client_key=client_key, eng=eng)
    return compute_outbound_lines(orders, fees_by_client=outbound_fees_by_client(tariff))


def outbound_month_summary(report: pd.DataFrame, *, fee: float | None) -> dict[str, Any]:
    if report.empty:
        return {
            "pallets": 0.0,
            "billed": 0.0,
            "orderLines": 0,
            "missingParcelCount": 0,
            "fee": fee,
        }
    missing = report[report["Status"].isin(["MISSING PARCELS", "MISSING SKU"])]
    return {
        "pallets": round_pallets(float(report["_qty_pallets"].sum())) or 0.0,
        "billed": round(float(report["_amount"].sum()), 2),
        "orderLines": int(len(report)),
        "missingParcelCount": int(missing["Order"].nunique()) if not missing.empty else 0,
        "fee": fee,
    }
