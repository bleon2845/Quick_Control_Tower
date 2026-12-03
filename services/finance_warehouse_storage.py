"""Warehouse Storage billing from Mintsoft ProductsInLocationReport."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.etl.mintsoft_asn_pallets import (
    build_product_pallet_lookups,
    parse_pallet_sizes,
    resolve_pallet_sizes,
)
from services.finance_warehouse_io import (
    coerce_number,
    coerce_text,
    colombia_today,
    month_bounds,
    round_pallets,
)
from services.finance_warehouse_schema import ensure_warehouse_billing_schema
from services.finance_warehouse_tariff import load_warehouse_tariff_df, storage_pallet_fee_for_client

TYPE_ALLOCATION = "ALLOCATION"
TYPE_QUARANTINE = "QUARANTINE"
BILLABLE_TYPES = frozenset({TYPE_ALLOCATION, TYPE_QUARANTINE})
STATUS_LOCATION_DUPLICATED = "Location Duplied"
_INSERT_CHUNK = 400

STORAGE_REPORT_COLUMNS: tuple[str, ...] = (
    "Client",
    "Warehouse",
    "Location",
    "Type",
    "Location Type",
    "SKU",
    "Description",
    "Quantity",
    "PalletSizes",
    "Occupancy %",
    "Qty Pallets",
    "Fee",
    "Amount",
    "Status",
)


def _log(msg: str) -> None:
    print(msg, flush=True)


def occupancy_pct(quantity: Any, pallet_sizes: Any) -> float | None:
    units = parse_pallet_sizes(pallet_sizes)
    qty = coerce_number(quantity)
    if units is None or units <= 0 or qty is None:
        return None
    return round(float(qty) / units * 100.0, 1)


def compute_storage_qty_pallets(
    quantity: Any,
    pallet_sizes: Any,
    location_type: str,
) -> float | None:
    """Allocation is always 1 occupied slot; Quarantine = Quantity / PalletSizes."""
    qty = coerce_number(quantity) or 0.0
    kind = str(location_type or "").strip().upper()
    if kind == TYPE_ALLOCATION:
        return 1.0 if qty > 0 else 0.0
    if kind != TYPE_QUARANTINE:
        return None
    units = parse_pallet_sizes(pallet_sizes)
    if units is None or units <= 0:
        return None
    return round_pallets(qty / units)


def _row_type(row: dict[str, Any]) -> str:
    for key in ("Type", "type"):
        value = coerce_text(row.get(key))
        if value:
            return value
    return ""


def _active_clients(eng: Engine | None = None) -> list[tuple[int, str]]:
    db = eng or engine
    sql = text(
        """
        SELECT mintsoft_id, COALESCE(NULLIF(TRIM(short_name), ''), name, CAST(mintsoft_id AS text))
        FROM mintsoft_client
        WHERE UPPER(TRIM(COALESCE(active, ''))) = 'Y'
        ORDER BY mintsoft_id
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).fetchall()
    out: list[tuple[int, str]] = []
    for mintsoft_id, name in rows:
        if mintsoft_id is None:
            continue
        out.append((int(mintsoft_id), str(name or "").strip() or str(int(mintsoft_id))))
    return out


def _pallet_sizes_from_asn(*, client_id: int, eng: Engine | None = None) -> dict[str, str]:
    db = eng or engine
    sql = text(
        """
        SELECT UPPER(TRIM(sku)) AS sku, pallet_sizes
        FROM mintsoft_asn_analytics
        WHERE client_id = :client_id
          AND sku IS NOT NULL
          AND btrim(sku) <> ''
          AND pallet_sizes IS NOT NULL
          AND btrim(pallet_sizes) <> ''
        ORDER BY booked_in_date DESC NULLS LAST
        """
    )
    lookup: dict[str, str] = {}
    try:
        with db.connect() as conn:
            rows = conn.execute(sql, {"client_id": client_id}).mappings().all()
    except Exception:
        return lookup
    for row in rows:
        sku = coerce_text(row.get("sku"))
        raw = coerce_text(row.get("pallet_sizes"))
        if sku and raw and sku not in lookup:
            lookup[sku] = raw
    return lookup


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


def _fmt_pct(value: Any) -> str:
    number = coerce_number(value)
    if number is None:
        return ""
    return f"{number:,.1f}"


def _location_key(row: pd.Series | dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("client_shortname") or "").strip().upper(),
        str(row.get("warehouse") or "").strip().upper(),
        str(row.get("location") or "").strip().upper(),
    )


def _alert_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text_value = str(value).strip()
    if text_value.lower() == "nan":
        return ""
    return text_value


def benecasa_non_quarantine_sku_alerts(locations_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Benecasa locations whose type is not Quarantine and that hold more than 2 SKUs."""
    if locations_df is None or locations_df.empty:
        return []
    needed = {"client_shortname", "location", "type", "sku"}
    if not needed.issubset(set(locations_df.columns)):
        return []

    frame = locations_df.copy()
    frame["_client"] = frame["client_shortname"].map(lambda value: _alert_text(value).upper())
    frame["_type"] = frame["type"].map(lambda value: _alert_text(value).upper())
    frame["_sku"] = frame["sku"].map(lambda value: _alert_text(value).upper())
    frame["_location"] = frame["location"].map(_alert_text)
    if "warehouse" in frame.columns:
        frame["_warehouse"] = frame["warehouse"].map(_alert_text)
    else:
        frame["_warehouse"] = ""

    subset = frame[
        (frame["_client"] == "BENECASA")
        & (frame["_type"] != TYPE_QUARANTINE)
        & (frame["_sku"] != "")
        & (frame["_location"] != "")
    ]
    if subset.empty:
        return []

    grouped = (
        subset.groupby(["_warehouse", "_location"], dropna=False)
        .agg(skuCount=("_sku", "nunique"), type=("type", "first"))
        .reset_index()
    )
    flagged = grouped[grouped["skuCount"] > 2].sort_values(
        ["_warehouse", "_location"],
        kind="stable",
    )
    alerts: list[dict[str, Any]] = []
    for _, row in flagged.iterrows():
        alerts.append(
            {
                "client": "BENECASA",
                "warehouse": str(row["_warehouse"] or ""),
                "location": str(row["_location"] or ""),
                "type": _alert_text(row["type"]),
                "skuCount": int(row["skuCount"]),
            }
        )
    return alerts


def compute_storage_lines(
    locations_df: pd.DataFrame,
    *,
    fees_by_client: dict[str, float | None] | None = None,
    fee: float | None = None,
) -> pd.DataFrame:
    if locations_df is None or locations_df.empty:
        return pd.DataFrame(
            columns=list(STORAGE_REPORT_COLUMNS)
            + ["_qty_pallets", "_amount", "highlightMissingPalletSizes"]
        )

    billed_allocation: set[tuple[str, str, str]] = set()
    ordered = locations_df.copy()
    if "sku" in ordered.columns:
        ordered = ordered.sort_values(
            by=["client_shortname", "warehouse", "location", "sku"],
            kind="stable",
        )

    rows: list[dict[str, Any]] = []
    for _, loc in ordered.iterrows():
        sku = str(loc.get("sku") or "").strip()
        quantity = coerce_number(loc.get("quantity")) or 0.0
        pallet_sizes = loc.get("pallet_sizes")
        loc_type = str(loc.get("type") or "").strip()
        kind = loc_type.upper()
        occ = coerce_number(loc.get("occupancy_pct"))
        if occ is None:
            occ = occupancy_pct(quantity, pallet_sizes)
        units = parse_pallet_sizes(pallet_sizes)
        client_key = str(loc.get("client_shortname") or "").strip().upper()
        client_fee = fee
        if fees_by_client is not None:
            client_fee = fees_by_client.get(client_key)

        qty_pallets: float | None
        duplicate_location = False
        if kind == TYPE_ALLOCATION:
            key = _location_key(loc)
            if quantity <= 0:
                qty_pallets = 0.0
            elif key in billed_allocation:
                qty_pallets = 0.0
                duplicate_location = True
            else:
                billed_allocation.add(key)
                qty_pallets = 1.0
        else:
            qty_pallets = compute_storage_qty_pallets(quantity, pallet_sizes, loc_type)

        status = "OK"
        amount: float | None = None
        missing_sizes = units is None or units <= 0
        if duplicate_location:
            status = STATUS_LOCATION_DUPLICATED
            amount = 0.0
        elif kind not in BILLABLE_TYPES:
            status = "SKIPPED TYPE"
        elif not sku:
            status = "MISSING SKU"
        elif missing_sizes:
            status = "MISSING PALLET SIZES"
        elif client_fee is None:
            status = "MISSING TARIFF"
        else:
            amount = round(float(qty_pallets or 0.0) * float(client_fee), 2)

        if kind == TYPE_ALLOCATION and status == "MISSING PALLET SIZES" and qty_pallets:
            if client_fee is not None:
                amount = round(float(qty_pallets) * float(client_fee), 2)

        rows.append(
            {
                "Client": str(loc.get("client_shortname") or ""),
                "Warehouse": str(loc.get("warehouse") or ""),
                "Location": str(loc.get("location") or ""),
                "Type": loc_type,
                "Location Type": str(loc.get("location_type") or ""),
                "SKU": sku,
                "Description": str(loc.get("product_name") or ""),
                "Quantity": quantity,
                "PalletSizes": pallet_sizes if pallet_sizes is not None and not pd.isna(pallet_sizes) else "",
                "Occupancy %": occ,
                "Qty Pallets": round_pallets(qty_pallets),
                "Fee": client_fee,
                "Amount": amount,
                "Status": status,
                "_qty_pallets": round_pallets(qty_pallets) or 0.0,
                "_amount": amount or 0.0,
                "highlightMissingPalletSizes": (not duplicate_location) and (missing_sizes or not sku),
            }
        )
    return pd.DataFrame(rows)


def storage_report_for_display(report: pd.DataFrame) -> pd.DataFrame:
    cols = list(STORAGE_REPORT_COLUMNS) + ["highlightMissingPalletSizes"]
    if report.empty:
        return pd.DataFrame(columns=cols)
    display = report.loc[:, [c for c in cols if c in report.columns]].copy()
    if "Quantity" in display.columns:
        display["Quantity"] = display["Quantity"].map(_fmt_number)
    if "Occupancy %" in display.columns:
        display["Occupancy %"] = display["Occupancy %"].map(_fmt_pct)
    for col in ("Qty Pallets", "Fee", "Amount"):
        if col == "Qty Pallets":
            display[col] = display[col].map(_fmt_pallets)
        elif col in display.columns:
            display[col] = display[col].map(_fmt_number)
    return display.fillna("")


def _latest_etl_date(
    year: int,
    month: int,
    *,
    client_key: str | None,
    eng: Engine | None = None,
) -> date | None:
    db = eng or engine
    start, end = month_bounds(year, month)
    sql = text(
        """
        SELECT MAX(etl_date)
        FROM analytics.storage_location_snapshot
        WHERE etl_date >= :start_at
          AND etl_date < :end_at
          AND (
            CAST(:all_clients AS boolean) = true
            OR UPPER(TRIM(COALESCE(client_shortname, ''))) = :client
          )
        """
    )
    all_clients = not client_key or client_key.lower() == "all"
    try:
        with db.connect() as conn:
            value = conn.execute(
                sql,
                {
                    "start_at": start,
                    "end_at": end,
                    "all_clients": all_clients,
                    "client": (client_key or "").upper(),
                },
            ).scalar()
    except Exception:
        return None
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


def _load_storage_snapshot_df(
    year: int,
    month: int,
    *,
    client_key: str | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    db = eng or engine
    etl_date = _latest_etl_date(year, month, client_key=client_key, eng=eng)
    if etl_date is None:
        return pd.DataFrame()
    sql = text(
        """
        SELECT
            client_shortname,
            warehouse,
            location,
            location_type,
            type,
            sku,
            product_name,
            quantity,
            pallet_sizes,
            occupancy_pct,
            qty_pallets,
            captured_at,
            etl_date
        FROM analytics.storage_location_snapshot
        WHERE etl_date = :etl_date
          AND (
            CAST(:all_clients AS boolean) = true
            OR UPPER(TRIM(COALESCE(client_shortname, ''))) = :client
          )
        ORDER BY client_shortname, warehouse, location, sku
        """
    )
    all_clients = not client_key or client_key.lower() == "all"
    try:
        with db.connect() as conn:
            return pd.read_sql(
                sql,
                conn,
                params={
                    "etl_date": etl_date,
                    "all_clients": all_clients,
                    "client": (client_key or "").upper(),
                },
            )
    except Exception:
        return pd.DataFrame()


def snapshot_captured_at(df: pd.DataFrame) -> str | None:
    if df is None or df.empty:
        return None
    if "etl_date" in df.columns:
        etl = pd.to_datetime(df["etl_date"], errors="coerce").max()
        if not pd.isna(etl):
            return etl.strftime("%Y-%m-%d")
    if "captured_at" not in df.columns:
        return None
    value = pd.to_datetime(df["captured_at"], errors="coerce").max()
    if pd.isna(value):
        return None
    ts = value.to_pydatetime()
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def ensure_storage_snapshot(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    capture_if_missing: bool = False,
    client_key: str | None = None,
) -> tuple[pd.DataFrame, str | None]:
    snapshot = _load_storage_snapshot_df(year, month, client_key=client_key, eng=eng)
    if snapshot.empty and capture_if_missing:
        try:
            refresh_warehouse_storage_snapshot(eng=eng, verbose=True)
            snapshot = _load_storage_snapshot_df(year, month, client_key=client_key, eng=eng)
        except Exception as exc:
            _log(f"Storage snapshot capture skipped: {exc}")
    return snapshot, snapshot_captured_at(snapshot)


def list_warehouse_billing_clients(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
) -> list[str]:
    db = eng or engine
    start, end = month_bounds(year, month)
    names: set[str] = set()
    queries = (
        text(
            """
            SELECT DISTINCT TRIM(client) AS name
            FROM warehouse_tariff
            WHERE TRIM(client) <> ''
            """
        ),
        text(
            """
            SELECT DISTINCT TRIM(client_shortname) AS name
            FROM mintsoft_asn_analytics
            WHERE booked_in_date >= :start_at
              AND booked_in_date < :end_at
              AND TRIM(COALESCE(client_shortname, '')) <> ''
            """
        ),
        text(
            """
            SELECT DISTINCT TRIM(client_shortname) AS name
            FROM analytics.storage_location_snapshot
            WHERE etl_date >= :start_at
              AND etl_date < :end_at
              AND TRIM(COALESCE(client_shortname, '')) <> ''
            """
        ),
        text(
            """
            SELECT DISTINCT TRIM(client_shortname) AS name
            FROM mintsoft_orders_analytics
            WHERE despatch_date >= :start_at
              AND despatch_date < :end_at
              AND TRIM(COALESCE(client_shortname, '')) <> ''
            """
        ),
    )
    try:
        with db.connect() as conn:
            for idx, sql in enumerate(queries):
                params = {} if idx == 0 else {"start_at": start, "end_at": end}
                for row in conn.execute(sql, params).fetchall():
                    name = str(row[0] or "").strip()
                    if name:
                        names.add(name.upper())
    except Exception:
        return ["All"]
    return ["All", *sorted(names)]


def storage_fees_by_client(tariff: pd.DataFrame) -> dict[str, float | None]:
    if tariff is None or tariff.empty:
        return {}
    fees: dict[str, float | None] = {}
    for client in tariff["client_key"].astype(str).str.upper().unique():
        fees[client] = storage_pallet_fee_for_client(tariff, client_key=client)
    return fees


def refresh_warehouse_storage_snapshot(
    *,
    etl_date: date | None = None,
    eng: Engine | None = None,
    verbose: bool = True,
    client_id: int | None = None,
) -> dict[str, Any]:
    """Fetch ProductsInLocationReport for active clients and store a dated snapshot."""
    ensure_warehouse_billing_schema(eng)
    db = eng or engine
    snap_date = etl_date or colombia_today()
    clients = _active_clients(eng=db)
    if client_id is not None:
        clients = [row for row in clients if row[0] == int(client_id)]
    if verbose:
        _log(f"Storage snapshot etl_date={snap_date.isoformat()} clients={len(clients)}")

    from services.api.product_list import fetch_products_for_client
    from services.api.products_in_location import fetch_products_in_location

    captured_at = datetime.now(timezone.utc)
    total_saved = 0
    matched = 0
    missing = 0
    skipped = 0
    api_rows = 0
    errors: list[str] = []

    delete_sql = text(
        """
        DELETE FROM analytics.storage_location_snapshot
        WHERE etl_date = :etl_date
          AND client_id = :client_id
        """
    )
    insert_sql = text(
        """
        INSERT INTO analytics.storage_location_snapshot (
            etl_date, analysis_year, analysis_month, client_id, client_shortname,
            warehouse, location, location_type, type, product_in_location_id,
            sku, product_name, quantity, pallet_sizes, occupancy_pct,
            qty_pallets, captured_at
        )
        VALUES (
            :etl_date, :analysis_year, :analysis_month, :client_id, :client_shortname,
            :warehouse, :location, :location_type, :type, :product_in_location_id,
            :sku, :product_name, :quantity, :pallet_sizes, :occupancy_pct,
            :qty_pallets, :captured_at
        )
        """
    )

    for cid, short_name in clients:
        try:
            products = fetch_products_for_client(cid)
        except Exception as exc:
            products = []
            errors.append(f"client {cid} Product/List: {exc}")
            if verbose:
                _log(f"  client {cid}: Product/List failed ({exc})")
        try:
            locations = fetch_products_in_location(cid)
        except Exception as exc:
            errors.append(f"client {cid} ProductsInLocationReport: {exc}")
            if verbose:
                _log(f"  client {cid}: location report failed ({exc})")
            continue

        api_rows += len(locations)
        by_id, by_sku = build_product_pallet_lookups(products)
        asn_fallback = _pallet_sizes_from_asn(client_id=cid, eng=db)
        records: list[dict[str, Any]] = []
        for row in locations:
            loc_type = _row_type(row)
            if loc_type.upper() not in BILLABLE_TYPES:
                skipped += 1
                continue
            sku = coerce_text(row.get("ProductSKU") or row.get("SKU") or row.get("sku"))
            pid = coerce_number(row.get("ProductId") or row.get("ProductID"))
            product_id = int(pid) if pid is not None and pid > 0 else None
            raw = resolve_pallet_sizes(product_id=product_id, sku=sku, by_id=by_id, by_sku=by_sku)
            if raw is None and sku:
                raw = asn_fallback.get(sku.upper())
            quantity = coerce_number(row.get("Quantity"))
            occ = occupancy_pct(quantity, raw)
            qty_pallets = compute_storage_qty_pallets(quantity, raw, loc_type)
            if raw:
                matched += 1
            else:
                missing += 1
            loc_id = coerce_number(row.get("ProductInLocationId"))
            if loc_id is None:
                skipped += 1
                continue
            records.append(
                {
                    "etl_date": snap_date,
                    "analysis_year": snap_date.year,
                    "analysis_month": snap_date.month,
                    "client_id": int(cid),
                    "client_shortname": coerce_text(row.get("Client")) or short_name,
                    "warehouse": coerce_text(row.get("Warehouse")),
                    "location": coerce_text(row.get("Location")) or "",
                    "location_type": coerce_text(row.get("LocationType")),
                    "type": loc_type,
                    "product_in_location_id": int(loc_id),
                    "sku": sku or "",
                    "product_name": coerce_text(row.get("ProductName")),
                    "quantity": quantity,
                    "pallet_sizes": raw,
                    "occupancy_pct": occ,
                    "qty_pallets": qty_pallets,
                    "captured_at": captured_at,
                }
            )
        with db.begin() as conn:
            conn.execute(delete_sql, {"etl_date": snap_date, "client_id": int(cid)})
            for start in range(0, len(records), _INSERT_CHUNK):
                conn.execute(insert_sql, records[start : start + _INSERT_CHUNK])
        total_saved += len(records)
        if verbose:
            _log(f"  client {cid} {short_name}: api={len(locations)} saved={len(records)}")

    result = {
        "ok": True,
        "etlDate": snap_date.isoformat(),
        "year": snap_date.year,
        "month": snap_date.month,
        "apiRows": api_rows,
        "saved": total_saved,
        "matched": matched,
        "missing": missing,
        "skipped": skipped,
        "errors": errors,
        "capturedAt": captured_at.strftime("%Y-%m-%d %H:%M UTC"),
    }
    if verbose:
        _log(f"  storage snapshot done saved={total_saved} etl_date={snap_date.isoformat()}")
    return result


def build_storage_report(
    year: int,
    month: int,
    *,
    client_key: str | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    ensure_warehouse_billing_schema(eng)
    tariff = load_warehouse_tariff_df(eng=eng)
    snapshot, _ = ensure_storage_snapshot(year, month, eng=eng, client_key=client_key)
    return compute_storage_lines(snapshot, fees_by_client=storage_fees_by_client(tariff))


def build_benecasa_storage_report(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    client_key: str | None = None,
) -> pd.DataFrame:
    return build_storage_report(year, month, eng=eng, client_key=client_key)


def storage_month_summary(report: pd.DataFrame, *, fee: float | None) -> dict[str, Any]:
    if report.empty:
        return {
            "pallets": 0.0,
            "billed": 0.0,
            "locationLines": 0,
            "missingSkuCount": 0,
            "fee": fee,
        }
    missing = report[report["Status"].isin(["MISSING PALLET SIZES", "MISSING SKU"])]
    return {
        "pallets": round_pallets(float(report["_qty_pallets"].sum())) or 0.0,
        "billed": round(float(report["_amount"].sum()), 2),
        "locationLines": int(len(report)),
        "missingSkuCount": int(missing["SKU"].nunique()) if not missing.empty else 0,
        "fee": fee,
    }


def load_storage_fee(*, eng: Engine | None = None, client_key: str = "BENECASA") -> float | None:
    tariff = load_warehouse_tariff_df(eng=eng)
    return storage_pallet_fee_for_client(tariff, client_key=client_key)
