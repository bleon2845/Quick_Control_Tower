"""Stamp Mintsoft PalletSizes and qty_pallets onto ASN analytics.

Uses ``GET /api/Product/List`` (one call per client). Does not persist the catalog.
Join key: Product.ID ↔ staging.mintsoft_asn_line.item_productid, with SKU fallback.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_warehouse_io import coerce_number, coerce_text, month_bounds
from services.finance_warehouse_schema import ensure_warehouse_billing_schema

_UPDATE_CHUNK = 400
_PRODUCT_LIST_TIMEOUT_S = 20
_DIMENSION_RE = re.compile(r"\d+\s*[x×]\s*\d+", re.IGNORECASE)


def _log(msg: str) -> None:
    print(msg, flush=True)


def parse_pallet_sizes(value: Any) -> float | None:
    """Units per pallet from Mintsoft PalletSizes. Dimension strings (48x40) are ignored."""
    if value is None:
        return None
    text_val = str(value).strip()
    if not text_val:
        return None
    if _DIMENSION_RE.search(text_val):
        return None
    return coerce_number(text_val)


def compute_qty_pallets(quantity_booked: Any, pallet_sizes: Any) -> float | None:
    units = parse_pallet_sizes(pallet_sizes)
    booked = coerce_number(quantity_booked)
    if units is None or units <= 0 or booked is None:
        return None
    return round(float(booked) / units, 4)


def _product_id(row: dict[str, Any]) -> int | None:
    for key in ("ID", "Id", "id", "ProductId", "ProductID", "productId"):
        value = coerce_number(row.get(key))
        if value is not None and value > 0:
            return int(value)
    return None


def _product_sku(row: dict[str, Any]) -> str | None:
    for key in ("SKU", "Sku", "sku"):
        value = coerce_text(row.get(key))
        if value:
            return value.upper()
    return None


def _product_pallet_sizes(row: dict[str, Any]) -> str | None:
    for key in ("PalletSizes", "PalletSize", "palletSizes", "pallet_sizes", "PALLETSIZES"):
        value = coerce_text(row.get(key))
        if value:
            return value
    return None


def build_product_pallet_lookups(
    products: list[dict[str, Any]],
) -> tuple[dict[int, str], dict[str, str]]:
    by_id: dict[int, str] = {}
    by_sku: dict[str, str] = {}
    for row in products:
        if not isinstance(row, dict):
            continue
        raw = _product_pallet_sizes(row)
        if raw is None:
            continue
        pid = _product_id(row)
        sku = _product_sku(row)
        if pid is not None:
            by_id[pid] = raw
        if sku:
            by_sku[sku] = raw
    return by_id, by_sku


def resolve_pallet_sizes(
    *,
    product_id: int | None,
    sku: str | None,
    by_id: dict[int, str],
    by_sku: dict[str, str],
) -> str | None:
    if product_id is not None and product_id in by_id:
        return by_id[product_id]
    key = str(sku or "").strip().upper()
    if key and key in by_sku:
        return by_sku[key]
    return None


def _client_ids_to_enrich(
    db: Engine,
    *,
    only_missing: bool,
    year: int | None = None,
    month: int | None = None,
) -> list[int]:
    extra_sql, extra_params = _booked_month_sql(year, month)
    sql = text(
        f"""
        SELECT DISTINCT a.client_id
        FROM analytics.asn_line AS a
        JOIN mintsoft_client AS c
          ON c.mintsoft_id = a.client_id
         AND upper(trim(coalesce(c.active, ''))) = 'Y'
        WHERE a.client_id IS NOT NULL
          AND (
            CAST(:only_missing AS boolean) = false
            OR a.pallet_sizes IS NULL
            OR btrim(a.pallet_sizes) = ''
          )
          {extra_sql}
        ORDER BY 1
        """
    )
    params: dict[str, Any] = {"only_missing": only_missing, **extra_params}
    with db.connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [int(r[0]) for r in rows if r[0] is not None]


def _booked_month_sql(year: int | None, month: int | None) -> tuple[str, dict[str, Any]]:
    if year is None or month is None:
        return "", {}
    start, end = month_bounds(year, month)
    return (
        " AND a.booked_in_date >= :start_at AND a.booked_in_date < :end_at",
        {"start_at": start, "end_at": end},
    )


def _load_asn_rows(
    db: Engine,
    client_id: int,
    *,
    only_missing: bool,
    year: int | None = None,
    month: int | None = None,
) -> list[dict[str, Any]]:
    extra_sql, extra_params = _booked_month_sql(year, month)
    sql = text(
        f"""
        SELECT
            a.client_id,
            a.asn_id,
            a.asn_item_id,
            a.quantity_booked,
            a.sku,
            s.item_productid,
            s.item_sku
        FROM analytics.asn_line AS a
        LEFT JOIN staging.mintsoft_asn_line AS s
          ON s.client_id = a.client_id
         AND s.asn_id = a.asn_id
         AND s.asn_item_id = a.asn_item_id
        WHERE a.client_id = :client_id
          AND (
            CAST(:only_missing AS boolean) = false
            OR a.pallet_sizes IS NULL
            OR btrim(a.pallet_sizes) = ''
          )
          {extra_sql}
        """
    )
    params: dict[str, Any] = {
        "client_id": client_id,
        "only_missing": only_missing,
        **extra_params,
    }
    with db.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()
    return [dict(r) for r in rows]


def _apply_updates(db: Engine, records: list[dict[str, Any]]) -> int:
    if not records:
        return 0
    sql = text(
        """
        UPDATE analytics.asn_line
        SET product_id = :product_id,
            pallet_sizes = :pallet_sizes,
            qty_pallets = :qty_pallets
        WHERE client_id = :client_id
          AND asn_id = :asn_id
          AND asn_item_id = :asn_item_id
        """
    )
    updated = 0
    for start in range(0, len(records), _UPDATE_CHUNK):
        chunk = records[start : start + _UPDATE_CHUNK]
        with db.begin() as conn:
            result = conn.execute(sql, chunk)
            updated += int(result.rowcount or 0)
    return updated


def refresh_asn_pallet_fields(
    *,
    eng: Engine | None = None,
    only_missing: bool = True,
    verbose: bool = True,
    year: int | None = None,
    month: int | None = None,
) -> dict[str, Any]:
    """Join Product/List PalletSizes onto ASN analytics and compute qty_pallets."""
    ensure_warehouse_billing_schema(eng)
    db = eng or engine
    from services.api.product_list import fetch_products_for_client

    client_ids = _client_ids_to_enrich(db, only_missing=only_missing, year=year, month=month)
    if verbose:
        mode = "missing rows only" if only_missing else "full overwrite"
        period = f" {year}-{month:02d}" if year and month else ""
        _log(f"ASN pallet enrich ({mode}{period}): {len(client_ids)} client(s)")

    total_updated = 0
    matched = 0
    missing = 0
    errors: list[str] = []

    for client_id in client_ids:
        try:
            if verbose:
                _log(f"  client {client_id}: Product/List…")
            pool = ThreadPoolExecutor(max_workers=1)
            try:
                products = pool.submit(
                    fetch_products_for_client,
                    client_id,
                    timeout=_PRODUCT_LIST_TIMEOUT_S,
                ).result(timeout=_PRODUCT_LIST_TIMEOUT_S)
            finally:
                pool.shutdown(wait=False, cancel_futures=True)
        except FuturesTimeout:
            msg = f"client {client_id}: Product/List timeout after {_PRODUCT_LIST_TIMEOUT_S}s"
            errors.append(msg)
            if verbose:
                _log(f"  {msg}")
            continue
        except Exception as exc:
            msg = f"client {client_id}: Product/List failed ({exc})"
            errors.append(msg)
            if verbose:
                _log(f"  {msg}")
            continue

        by_id, by_sku = build_product_pallet_lookups(products)
        rows = _load_asn_rows(
            db, client_id, only_missing=only_missing, year=year, month=month
        )
        payload: list[dict[str, Any]] = []
        client_matched = 0
        client_missing = 0
        for row in rows:
            pid = coerce_number(row.get("item_productid"))
            product_id = int(pid) if pid is not None and pid > 0 else None
            sku = coerce_text(row.get("item_sku") or row.get("sku"))
            raw = resolve_pallet_sizes(product_id=product_id, sku=sku, by_id=by_id, by_sku=by_sku)
            qty = compute_qty_pallets(row.get("quantity_booked"), raw)
            if raw:
                client_matched += 1
            else:
                client_missing += 1
            payload.append(
                {
                    "client_id": int(row["client_id"]),
                    "asn_id": int(row["asn_id"]),
                    "asn_item_id": int(row["asn_item_id"]),
                    "product_id": product_id,
                    "pallet_sizes": raw,
                    "qty_pallets": qty,
                }
            )
        total_updated += _apply_updates(db, payload)
        matched += client_matched
        missing += client_missing
        if verbose:
            _log(
                f"  client {client_id}: products={len(products)} "
                f"rows={len(rows)} matched={client_matched} missing={client_missing}"
            )

    result = {
        "ok": True,
        "clients": len(client_ids),
        "updated": total_updated,
        "matched": matched,
        "missing": missing,
        "errors": errors,
        "onlyMissing": only_missing,
        "year": year,
        "month": month,
    }
    if verbose:
        _log(
            f"ASN pallet enrich done — updated={total_updated} "
            f"matched={matched} missing={missing}"
        )
    return result
