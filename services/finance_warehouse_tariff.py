"""Warehouse settlement tariff (Client / Service / Item / Fee)."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_warehouse_io import (
    coerce_number,
    coerce_text,
    normalize_header,
    read_tabular_file,
)
from services.finance_warehouse_schema import ensure_warehouse_billing_schema

TARIFF_COLUMNS: tuple[str, ...] = ("client", "service", "item", "fee")

_HEADER_ALIASES: dict[str, str] = {
    "CLIENT": "client",
    "CLIENTE": "client",
    "SERVICE": "service",
    "SERVICIO": "service",
    "ITEM": "item",
    "RUBRO": "item",
    "FEE": "fee",
    "TARIFA": "fee",
    "RATE": "fee",
    "PRICE": "fee",
    "VALOR": "fee",
}

_TEMPLATE_ROWS: tuple[tuple[str, str, str, str], ...] = (
    ("Benecasa", "Receiving", "In x Pallet", "35"),
    ("Benecasa", "Storage", "Pallet (up to 48 x 40 x 60 inches)", "24"),
    ("Benecasa", "Outbound", "Out Pallet", "17"),
    ("Landers", "RECEIVING", "Loading / Unloading Container 20' - Pallet", "300"),
)


def build_warehouse_tariff_template_csv() -> bytes:
    frame = pd.DataFrame(
        [dict(zip(("Client", "Service", "Item", "Fee"), row, strict=True)) for row in _TEMPLATE_ROWS]
    )
    return frame.to_csv(index=False).encode("utf-8-sig")


def parse_warehouse_tariff_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    raw = read_tabular_file(file_bytes, filename=filename)
    if raw.empty:
        raise ValueError("The warehouse tariff file is empty.")

    rename_map: dict[str, str] = {}
    for col in raw.columns:
        canonical = _HEADER_ALIASES.get(normalize_header(col))
        if canonical and canonical not in rename_map.values():
            rename_map[col] = canonical
    missing = [c for c in TARIFF_COLUMNS if c not in rename_map.values()]
    if missing:
        found = ", ".join(str(c) for c in raw.columns)
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}. Detected columns: {found}"
        )

    out = raw.rename(columns=rename_map).loc[:, list(TARIFF_COLUMNS)].copy()
    return out


def validate_warehouse_tariff_df(df: pd.DataFrame) -> tuple[bool, list[str]]:
    errors: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for idx, row in df.iterrows():
        row_label = int(idx) + 2
        missing_fields: list[str] = []
        client = coerce_text(row.get("client"))
        service = coerce_text(row.get("service"))
        item = coerce_text(row.get("item"))
        fee = coerce_number(row.get("fee"))
        if client is None:
            missing_fields.append("Client")
        if service is None:
            missing_fields.append("Service")
        if item is None:
            missing_fields.append("Item")
        if fee is None:
            missing_fields.append("Fee")
        if missing_fields:
            errors.append(f"Row {row_label}: missing {', '.join(missing_fields)}.")
            continue
        if fee is not None and fee < 0:
            errors.append(f"Row {row_label}: Fee must be zero or greater.")
            continue
        key = (
            (client or "").upper(),
            (service or "").upper(),
            (item or "").upper(),
        )
        if key in seen:
            errors.append(
                f"Row {row_label}: duplicate Client/Service/Item "
                f"{client} / {service} / {item}."
            )
        seen.add(key)
    return not errors, errors


def normalize_warehouse_tariff_df(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        client = coerce_text(row.get("client"))
        service = coerce_text(row.get("service"))
        item = coerce_text(row.get("item"))
        fee = coerce_number(row.get("fee"))
        if client is None or service is None or item is None or fee is None:
            continue
        rows.append(
            {
                "client": client,
                "service": service,
                "item": item,
                "fee": fee,
                "client_key": client.upper(),
                "service_key": service.upper(),
                "item_key": item.upper(),
            }
        )
    return pd.DataFrame(rows)


def upsert_warehouse_tariff_rows(
    df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> dict[str, Any]:
    """Replace tariff rows for every client present in the file."""
    ensure_warehouse_billing_schema(eng)
    normalized = normalize_warehouse_tariff_df(df)
    if normalized.empty:
        raise ValueError("No valid tariff rows to save.")

    db = eng or engine
    clients = sorted({str(v) for v in normalized["client_key"].tolist()})
    records = normalized.to_dict(orient="records")
    with db.begin() as conn:
        conn.execute(
            text("DELETE FROM warehouse_tariff WHERE client_key IN :clients").bindparams(
                bindparam("clients", expanding=True)
            ),
            {"clients": tuple(clients)},
        )
        conn.execute(
            text(
                """
                INSERT INTO warehouse_tariff (
                    client_key, service_key, item_key,
                    client, service, item, fee, updated_at
                )
                VALUES (
                    :client_key, :service_key, :item_key,
                    :client, :service, :item, :fee, now()
                )
                """
            ),
            records,
        )
    return {"rows": len(records), "clients": clients, "inserted": len(records)}


def load_warehouse_tariff_df(*, eng: Engine | None = None) -> pd.DataFrame:
    ensure_warehouse_billing_schema(eng)
    db = eng or engine
    try:
        with db.connect() as conn:
            return pd.read_sql(
                text(
                    """
                    SELECT client, service, item, fee, client_key, service_key, item_key
                    FROM warehouse_tariff
                    ORDER BY client, service, item
                    """
                ),
                conn,
            )
    except Exception:
        return pd.DataFrame()


def warehouse_tariff_row_count(*, eng: Engine | None = None) -> int:
    ensure_warehouse_billing_schema(eng)
    db = eng or engine
    with db.connect() as conn:
        value = conn.execute(text("SELECT COUNT(*) FROM warehouse_tariff")).scalar()
    return int(value or 0)


def receiving_pallet_fee_for_client(
    tariff_df: pd.DataFrame,
    *,
    client_key: str,
) -> float | None:
    """Phase I: Receiving fee billed per inbound pallet."""
    if tariff_df.empty:
        return None
    client = str(client_key or "").strip().upper()
    subset = tariff_df[tariff_df["client_key"].astype(str).str.upper() == client]
    if subset.empty:
        subset = tariff_df[tariff_df["client"].astype(str).str.strip().str.upper() == client]
    if subset.empty:
        return None

    service = subset["service"].astype(str)
    receiving = subset[service.str.contains(r"receiv", case=False, regex=True)]
    if receiving.empty:
        receiving = subset

    item = receiving["item"].astype(str)
    pallet = receiving[item.str.contains(r"pallet|pllt|plt", case=False, regex=True)]
    if pallet.empty:
        pallet = receiving

    pallet_item = pallet["item"].astype(str)
    preferred = pallet[pallet_item.str.contains(r"in\s*x\s*pallet|pallet in", case=False, regex=True)]
    chosen = preferred if not preferred.empty else pallet
    fee = coerce_number(chosen.iloc[0]["fee"])
    return fee


def storage_pallet_fee_for_client(
    tariff_df: pd.DataFrame,
    *,
    client_key: str,
) -> float | None:
    """Storage fee billed per occupied pallet / location occupancy."""
    if tariff_df.empty:
        return None
    client = str(client_key or "").strip().upper()
    subset = tariff_df[tariff_df["client_key"].astype(str).str.upper() == client]
    if subset.empty:
        subset = tariff_df[tariff_df["client"].astype(str).str.strip().str.upper() == client]
    if subset.empty:
        return None

    service = subset["service"].astype(str)
    storage = subset[service.str.contains(r"storag", case=False, regex=True)]
    if storage.empty:
        return None

    item = storage["item"].astype(str)
    pallet = storage[item.str.contains(r"pallet|pllt|plt", case=False, regex=True)]
    chosen = pallet if not pallet.empty else storage
    fee = coerce_number(chosen.iloc[0]["fee"])
    return fee


def outbound_pallet_fee_for_client(
    tariff_df: pd.DataFrame,
    *,
    client_key: str,
) -> float | None:
    """Outbound fee billed per order NumberOfParcels (Out Pallet)."""
    if tariff_df.empty:
        return None
    client = str(client_key or "").strip().upper()
    subset = tariff_df[tariff_df["client_key"].astype(str).str.upper() == client]
    if subset.empty:
        subset = tariff_df[tariff_df["client"].astype(str).str.strip().str.upper() == client]
    if subset.empty:
        return None

    service = subset["service"].astype(str)
    outbound = subset[service.str.contains(r"out\s*bound|outbound", case=False, regex=True)]
    if outbound.empty:
        return None

    item = outbound["item"].astype(str)
    preferred = outbound[item.str.contains(r"out\s*pallet", case=False, regex=True)]
    if preferred.empty:
        preferred = outbound[item.str.contains(r"pallet|pllt|plt", case=False, regex=True)]
    chosen = preferred if not preferred.empty else outbound
    return coerce_number(chosen.iloc[0]["fee"])
