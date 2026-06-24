"""
Sincroniza productos Mintsoft y conserva solo el cartón más reciente por producto.

1. ``GET /api/Product/List`` por cliente activo (``mintsoft_client.active = 'Y'``).
2. ``GET /api/Product/{id}/Cartons`` por producto.
3. Ordena cartones por ``LastUpdated`` y guarda el más reciente en ``mintsoft_products_cartons``.
4. Refresca ``mintsoft_analysis_container`` (ASN no BOOKEDIN + cartón).
"""

from __future__ import annotations

import os
import time
from typing import Any

import pandas as pd
from sqlalchemy import text

from services.api.product_cartons import fetch_cartons_for_product
from services.api.product_list import (
    PRODUCT_LIST_ENDPOINT,
    fetch_products_for_client,
    get_product_client_ids_from_db,
)
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.mintsoft_container_analytics_transform import (
    refresh_mintsoft_analysis_container,
)
from services.etl.mintsoft_product_carton_select import extract_pallet_sizes, pick_latest_carton
from services.etl.schema_bootstrap import ensure_mintsoft_products_schema
from services.etl.sync_run_log import PIPELINE_MINTSOFT_PRODUCT_CARTONS, register_etl_sync

_CARTON_SLEEP_SEC = float(os.environ.get("ETL_PRODUCT_CARTONS_SLEEP", "0.05"))


def _log(msg: str) -> None:
    print(msg, flush=True)


def _sql_value(val: object) -> object:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    return val


def _parse_timestamptz(val: object) -> object:
    val = _sql_value(val)
    if val is None:
        return None
    ts = pd.to_datetime(val, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().replace(microsecond=0)


def _coerce_int(val: object) -> int | None:
    val = _sql_value(val)
    if val is None:
        return None
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _coerce_numeric(val: object) -> float | None:
    val = _sql_value(val)
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _normalize_keys(row: dict[str, Any]) -> dict[str, Any]:
    return {
        str(k).strip().replace(".", "_").upper(): v
        for k, v in row.items()
    }


def _first_present(norm: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in norm and _sql_value(norm[key]) is not None:
            return norm[key]
    return None


def _product_row_to_id(product: dict[str, Any]) -> int | None:
    norm = _normalize_keys(product)
    return _coerce_int(_first_present(norm, "ID", "PRODUCTID", "PRODUCT_ID"))


def _carton_row_to_params(
    *,
    client_id: int,
    product: dict[str, Any],
    carton: dict[str, Any],
) -> dict[str, Any]:
    pnorm = _normalize_keys(product)
    cnorm = _normalize_keys(carton)

    product_id = _product_row_to_id(product)
    if product_id is None:
        raise ValueError("Producto sin ID")

    carton_id = _coerce_int(_first_present(cnorm, "ID", "CARTONID", "CARTON_ID"))
    carton_last_updated = _parse_timestamptz(
        _first_present(cnorm, "LASTUPDATED", "LAST_UPDATED", "UPDATED", "MODIFIED")
    )

    return {
        "client_id": int(client_id),
        "mintsoft_product_id": int(product_id),
        "sku": _sql_value(_first_present(pnorm, "SKU", "PRODUCTSKU")),
        "product_name": _sql_value(_first_present(pnorm, "NAME", "PRODUCTNAME")),
        "carton_id": carton_id,
        "carton_quantity": _coerce_numeric(
            _first_present(cnorm, "QUANTITY", "QTY", "UNITS")
        ),
        "carton_height": _coerce_numeric(_first_present(cnorm, "HEIGHT", "H")),
        "carton_width": _coerce_numeric(_first_present(cnorm, "WIDTH", "W")),
        "carton_depth": _coerce_numeric(
            _first_present(cnorm, "DEPTH", "LENGTH", "D")
        ),
        "carton_weight": _coerce_numeric(_first_present(cnorm, "WEIGHT")),
        "carton_barcode": _sql_value(_first_present(cnorm, "BARCODE", "EAN", "UPC")),
        "carton_last_updated": carton_last_updated,
        "pallet_sizes": extract_pallet_sizes(product),
        "product_payload": dumps_jsonb(product),
        "carton_payload": dumps_jsonb(carton),
    }


_UPSERT_SQL = text(
    """
    INSERT INTO mintsoft_products_cartons (
        client_id, mintsoft_product_id,
        sku, product_name,
        carton_id, carton_quantity,
        carton_height, carton_width, carton_depth, carton_weight,
        carton_barcode, carton_last_updated,
        pallet_sizes,
        product_payload, carton_payload,
        api_last_seen_at, db_updated_at
    )
    VALUES (
        :client_id, :mintsoft_product_id,
        :sku, :product_name,
        :carton_id, :carton_quantity,
        :carton_height, :carton_width, :carton_depth, :carton_weight,
        :carton_barcode, :carton_last_updated,
        CAST(:pallet_sizes AS jsonb),
        CAST(:product_payload AS jsonb), CAST(:carton_payload AS jsonb),
        now(), now()
    )
    ON CONFLICT (client_id, mintsoft_product_id)
    DO UPDATE SET
        sku = EXCLUDED.sku,
        product_name = EXCLUDED.product_name,
        carton_id = EXCLUDED.carton_id,
        carton_quantity = EXCLUDED.carton_quantity,
        carton_height = EXCLUDED.carton_height,
        carton_width = EXCLUDED.carton_width,
        carton_depth = EXCLUDED.carton_depth,
        carton_weight = EXCLUDED.carton_weight,
        carton_barcode = EXCLUDED.carton_barcode,
        carton_last_updated = EXCLUDED.carton_last_updated,
        pallet_sizes = EXCLUDED.pallet_sizes,
        product_payload = EXCLUDED.product_payload,
        carton_payload = EXCLUDED.carton_payload,
        api_last_seen_at = now(),
        db_updated_at = now()
    """
)


def upsert_product_carton_row(params: dict[str, Any]) -> None:
    with engine.begin() as conn:
        conn.execute(_UPSERT_SQL, params)


def sync_cartons_for_client(client_id: int) -> tuple[int, int, int, float]:
    """
    Devuelve (productos API, productos con cartón, upserts, segundos API).
    """
    t_api = time.perf_counter()
    products = fetch_products_for_client(client_id)
    api_elapsed = time.perf_counter() - t_api

    with_carton = 0
    upserted = 0

    for product in products:
        product_id = _product_row_to_id(product)
        if product_id is None:
            continue

        try:
            cartons = fetch_cartons_for_product(product_id)
        except Exception as exc:
            _log(f"    Producto {product_id}: error cartons — {exc}")
            if _CARTON_SLEEP_SEC > 0:
                time.sleep(_CARTON_SLEEP_SEC)
            continue

        latest = pick_latest_carton(cartons)
        if latest is None:
            if _CARTON_SLEEP_SEC > 0:
                time.sleep(_CARTON_SLEEP_SEC)
            continue

        with_carton += 1
        try:
            params = _carton_row_to_params(
                client_id=client_id,
                product=product,
                carton=latest,
            )
            upsert_product_carton_row(params)
            upserted += 1
        except (ValueError, TypeError) as exc:
            _log(f"    Producto {product_id}: omitido — {exc}")

        if _CARTON_SLEEP_SEC > 0:
            time.sleep(_CARTON_SLEEP_SEC)

    return len(products), with_carton, upserted, api_elapsed


def run_sync(*, triggered_by: str = "manual") -> int:
    total_upserted = 0
    total_api_elapsed = 0.0
    try:
        t0 = time.perf_counter()
        _log("\nAsegurando esquema PostgreSQL (mintsoft_products_cartons)…\n")
        ensure_mintsoft_products_schema(engine)

        client_ids = get_product_client_ids_from_db()
        if not client_ids:
            _log(
                "No hay clientes activos (active='Y') en mintsoft_client. "
                "Ejecute: python -m services.etl.sync_mintsoft_clients"
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_PRODUCT_CARTONS,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
            )
            return 0

        _log(
            f"\nSincronizando cartones ({PRODUCT_LIST_ENDPOINT} + Cartons) "
            f"para {len(client_ids)} clientes activos…\n"
        )

        for client_id in client_ids:
            try:
                n_products, n_with_carton, upserted, api_elapsed = sync_cartons_for_client(
                    client_id
                )
                total_upserted += upserted
                total_api_elapsed += api_elapsed
                _log(
                    f"  Cliente {client_id}: {n_products} productos -> "
                    f"{n_with_carton} con cartón -> {upserted} upserts; "
                    f"API {api_elapsed:.1f}s"
                )
            except Exception as exc:
                _log(f"  Cliente {client_id}: ERROR — {exc}")

        register_etl_sync(
            PIPELINE_MINTSOFT_PRODUCT_CARTONS,
            status="success",
            rows_upserted=total_upserted,
            triggered_by=triggered_by,
        )

        _log("\nRefrescando mintsoft_analysis_container…\n")
        n_analysis = refresh_mintsoft_analysis_container(engine)

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_cartons = conn.execute(
                text("SELECT count(*) FROM public.mintsoft_products_cartons")
            ).scalar()
            n_container = conn.execute(
                text("SELECT count(*) FROM public.mintsoft_analysis_container")
            ).scalar()

        total_elapsed = time.perf_counter() - t0
        _log(
            f"\nSYNC PRODUCT CARTONS OK — upsert: {total_upserted}; "
            f"mintsoft_products_cartons: {n_cartons}; "
            f"mintsoft_analysis_container: {n_container} (refresh {n_analysis}); "
            f"API total {total_api_elapsed:.1f}s; "
            f"total {total_elapsed:.1f}s (base={db_name!r})"
        )
        return total_upserted

    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_PRODUCT_CARTONS,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    run_sync()
