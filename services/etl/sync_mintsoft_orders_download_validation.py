"""
Descarga Mintsoft Orders a tabla plana de validación (``mintsoft_orders_download_validation``).

Misma extracción API que ``sync_mintsoft_orders`` (``ETL_ORDERS_DATE_RANGE``, clientes, páginas).
Cada corrida **reemplaza** el contenido de la tabla: TRUNCATE + INSERT del snapshot API.

- Sin ``row_payload``; columnas tipadas para filtrar en SQL.
- ``api_page`` marca la página API de cada fila.
- Insert por chunk con commit independiente y reintentos (RDS remoto).

Uso:
  python scripts/sync_mintsoft_orders_download_validation.py
  python -m services.etl.sync_mintsoft_orders_download_validation
"""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Any
from uuid import uuid4

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.api.orders_list import (
    DEFAULT_MAX_PAGES_PER_CLIENT,
    ORDERS_LIST_ENDPOINT,
    build_orders_detail_records,
    describe_etl_orders_date_range,
    fetch_orders_for_client_ids,
    format_client_pages_plan,
    get_etl_order_client_ids,
    resolve_etl_orders_date_range,
)
from services.database import engine
from services.etl.mintsoft_client_shortname_lookup import (
    backfill_validation_client_short_names,
    load_mintsoft_client_shortname_lookup,
    resolve_client_short_name,
)
from services.warehouse_schema_requirements import (
    MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
    require_warehouse_relations,
)
from services.etl.etl_timing import print_timing_breakdown
from services.etl.sync_run_log import (
    PIPELINE_MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
    register_etl_sync,
)

_INSERT_CHUNK_SIZE = int(os.environ.get("ETL_ORDERS_VALIDATION_INSERT_CHUNK", "250"))
_INSERT_MAX_RETRIES = int(os.environ.get("ETL_ORDERS_VALIDATION_INSERT_RETRIES", "3"))

_ORDERS_VALIDATION_TIMING_PHASES: tuple[tuple[str, str], ...] = (
    ("schema", "Esquema DDL"),
    ("api", "Extracción API"),
    ("transform", "Transform + mapeo validación"),
    ("db", "TRUNCATE + INSERT snapshot"),
)


class PartialValidationInsertError(RuntimeError):
    """Fallo a mitad del insert; ``rows_committed`` filas ya persistidas."""

    def __init__(self, message: str, *, rows_committed: int) -> None:
        super().__init__(message)
        self.rows_committed = rows_committed


_TRUNCATE_SQL = text("TRUNCATE TABLE mintsoft_orders_download_validation")

_INSERT_SQL = text(
    """
    INSERT INTO mintsoft_orders_download_validation (
        validation_run_id,
        api_page,
        client_id,
        order_id,
        order_item_id,
        order_number,
        order_status_id,
        order_status_name,
        order_date,
        despatch_date,
        required_despatch_date,
        picking_finish_time,
        mintsoft_clientid,
        client_short_name,
        requested_client_id,
        channel_name,
        warehouse_id,
        external_order_reference,
        firstname,
        company_name,
        postcode,
        town,
        item_sku,
        item_quantity,
        item_productid,
        courier_service_id,
        total_items,
        downloaded_at
    )
    VALUES (
        :validation_run_id,
        :api_page,
        :client_id,
        :order_id,
        :order_item_id,
        :order_number,
        :order_status_id,
        :order_status_name,
        :order_date,
        :despatch_date,
        :required_despatch_date,
        :picking_finish_time,
        :mintsoft_clientid,
        :client_short_name,
        :requested_client_id,
        :channel_name,
        :warehouse_id,
        :external_order_reference,
        :firstname,
        :company_name,
        :postcode,
        :town,
        :item_sku,
        :item_quantity,
        :item_productid,
        :courier_service_id,
        :total_items,
        now()
    )
    """
)


def _log(msg: str) -> None:
    print(msg, flush=True)


def _normalize_row_keys(row: dict[str, Any]) -> dict[str, Any]:
    return {
        str(key).strip().replace(".", "_").upper(): value
        for key, value in row.items()
    }


def _pick(norm: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = norm.get(key)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return None


def _coerce_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        if isinstance(value, float) and pd.isna(value):
            return None
    except TypeError:
        pass
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _coerce_numeric(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if isinstance(value, float) and pd.isna(value):
            return None
    except TypeError:
        pass
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _coerce_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        if isinstance(value, float) and pd.isna(value):
            return None
    except TypeError:
        pass
    if isinstance(value, datetime):
        return value
    if isinstance(value, pd.Timestamp):
        return None if pd.isna(value) else value.to_pydatetime()
    text_val = str(value).strip()
    if not text_val:
        return None
    parsed = pd.to_datetime(text_val, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    dt = parsed.to_pydatetime()
    return dt.replace(microsecond=0)


def _prepare_insert_connection(conn) -> None:
    conn.execute(text("SET lock_timeout = '120s'"))
    conn.execute(text("SET statement_timeout = '600s'"))


def insert_validation_rows(
    params_list: list[dict[str, Any]],
    *,
    eng: Engine | None = None,
    chunk_size: int | None = None,
    max_retries: int | None = None,
) -> int:
    """
    Reemplaza el snapshot: TRUNCATE + INSERT de ``params_list``.

    El TRUNCATE ocurre en la misma transacción que el **primer** chunk insertado;
    si ese chunk falla tras todos los reintentos, la tabla anterior no se borra.
    """
    db = eng or engine
    size = chunk_size if chunk_size is not None else _INSERT_CHUNK_SIZE
    retries = max_retries if max_retries is not None else _INSERT_MAX_RETRIES

    if not params_list:
        _log("  Sin filas API guardables — vaciando mintsoft_orders_download_validation (TRUNCATE)")
        with db.begin() as conn:
            _prepare_insert_connection(conn)
            conn.execute(_TRUNCATE_SQL)
        return 0

    total = len(params_list)
    n_chunks = (total + size - 1) // size
    inserted = 0
    _log(
        f"  Reemplazando snapshot: TRUNCATE + {total:,} fila(s) API "
        f"({n_chunks} chunk(s) de {size})"
    )

    for chunk_idx, start in enumerate(range(0, total, size), start=1):
        chunk = params_list[start : start + size]
        truncate_first = chunk_idx == 1

        for attempt in range(1, retries + 1):
            try:
                with db.begin() as conn:
                    _prepare_insert_connection(conn)
                    if truncate_first:
                        conn.execute(_TRUNCATE_SQL)
                    conn.execute(_INSERT_SQL, chunk)
                break
            except OperationalError as exc:
                if attempt >= retries:
                    raise PartialValidationInsertError(
                        f"Insert failed at chunk {chunk_idx}/{n_chunks} "
                        f"after {inserted:,} row(s) already committed",
                        rows_committed=inserted,
                    ) from exc
                wait_s = min(2.0 * attempt, 10.0)
                _log(
                    f"  Chunk {chunk_idx}/{n_chunks} failed ({exc.__class__.__name__}); "
                    f"retry {attempt}/{retries} in {wait_s:.0f}s…"
                )
                time.sleep(wait_s)

        inserted += len(chunk)
        if n_chunks > 1 and (chunk_idx % 10 == 0 or chunk_idx == n_chunks):
            _log(
                f"  Inserted {inserted:,}/{total:,} validation rows "
                f"({chunk_idx}/{n_chunks} chunks)"
            )

    return inserted


def detail_row_to_validation_params(
    row: dict[str, Any],
    *,
    validation_run_id,
    client_shortname_lookup: dict[int, str] | None = None,
) -> dict[str, Any] | None:
    lookup = client_shortname_lookup or {}
    norm = _normalize_row_keys(row)
    api_page = _coerce_int(_pick(norm, "_API_PAGE", "API_PAGE"))
    if api_page is None:
        return None

    client_id = _coerce_int(
        _pick(norm, "REQUESTED_CLIENT_ID", "_REQUESTED_CLIENT_ID")
    )
    order_id = _coerce_int(_pick(norm, "ID"))
    if client_id is None or order_id is None:
        return None

    order_item_id = _coerce_int(_pick(norm, "ITEM_ID")) or 0

    resolved_short_name = resolve_client_short_name(
        client_id,
        _pick(norm, "CLIENTSHORTNAME", "CLIENT_SHORT_NAME"),
        lookup=lookup,
    )

    return {
        "validation_run_id": validation_run_id,
        "api_page": api_page,
        "client_id": client_id,
        "order_id": order_id,
        "order_item_id": order_item_id,
        "order_number": _pick(norm, "ORDERNUMBER", "ORDER_NUMBER"),
        "order_status_id": _coerce_int(_pick(norm, "ORDERSTATUSID", "ORDER_STATUS_ID")),
        "order_status_name": _pick(norm, "ORDER_STATUS_NAME", "ORDERSTATUSNAME"),
        "order_date": _coerce_timestamp(_pick(norm, "ORDERDATE", "ORDER_DATE")),
        "despatch_date": _coerce_timestamp(_pick(norm, "DESPATCHDATE", "DESPATCH_DATE")),
        "required_despatch_date": _coerce_timestamp(
            _pick(norm, "REQUIREDDESPATCHDATE", "REQUIRED_DESPATCH_DATE")
        ),
        "picking_finish_time": _coerce_timestamp(
            _pick(
                norm,
                "PICKINGFINISHTIME_EFFECTIVE",
                "PICKINGFINISHTIME",
                "PICKING_FINISH_TIME",
            )
        ),
        "mintsoft_clientid": _coerce_int(_pick(norm, "MINTSOFTCLIENTID", "CLIENTID")),
        "client_short_name": resolved_short_name,
        "requested_client_id": client_id,
        "channel_name": _pick(norm, "CHANNEL_NAME", "CHANNEL"),
        "warehouse_id": _coerce_int(_pick(norm, "WAREHOUSEID", "WAREHOUSE_ID")),
        "external_order_reference": _pick(
            norm, "EXTERNALORDERREFERENCE", "EXTERNAL_ORDER_REFERENCE"
        ),
        "firstname": _pick(norm, "FIRSTNAME", "FIRST_NAME"),
        "company_name": _pick(norm, "COMPANYNAME", "COMPANY_NAME"),
        "postcode": _pick(norm, "POSTCODE", "POST_CODE"),
        "town": _pick(norm, "TOWN", "CITY"),
        "item_sku": _pick(norm, "ITEM_SKU", "ITEMSKU"),
        "item_quantity": _coerce_numeric(_pick(norm, "ITEM_QUANTITY", "ITEMQUANTITY")),
        "item_productid": _coerce_int(_pick(norm, "ITEM_PRODUCTID", "ITEMPRODUCTID")),
        "courier_service_id": _coerce_int(
            _pick(norm, "COURIERSERVICEID", "COURIER_SERVICE_ID")
        ),
        "total_items": _coerce_numeric(_pick(norm, "TOTALITEMS", "TOTAL_ITEMS")),
    }


def build_validation_params(
    detail_rows: list[dict[str, Any]],
    *,
    validation_run_id,
    client_shortname_lookup: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    params: list[dict[str, Any]] = []
    for row in detail_rows:
        record = detail_row_to_validation_params(
            row,
            validation_run_id=validation_run_id,
            client_shortname_lookup=client_shortname_lookup,
        )
        if record is not None:
            params.append(record)
    return params


def summarize_rows_by_page(params: list[dict[str, Any]]) -> dict[int, int]:
    counts: dict[int, int] = {}
    for row in params:
        page = int(row["api_page"])
        counts[page] = counts.get(page, 0) + 1
    return dict(sorted(counts.items()))


def run_sync(*, triggered_by: str = "manual") -> int:
    batch_id = uuid4()
    validation_run_id = uuid4()
    timings: dict[str, float] = {}
    try:
        t0 = time.perf_counter()

        t_phase = time.perf_counter()
        _log("Asegurando esquema mintsoft_orders_download_validation…")
        require_warehouse_relations(engine, MINTSOFT_ORDERS_DOWNLOAD_VALIDATION)
        timings["schema"] = time.perf_counter() - t_phase

        client_ids = get_etl_order_client_ids()
        if not client_ids:
            _log(
                "No hay clientes activos (active='Y') en mintsoft_client. "
                "Ejecute: python -m services.etl.sync_mintsoft_clients"
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            return 0

        api_date_params, use_date_filter, months_back, date_range_mode = resolve_etl_orders_date_range()
        pages_override = os.environ.get("ETL_ORDERS_MAX_PAGES", "").strip()

        if pages_override:
            _log(
                f"\nDescarga validación Orders ({ORDERS_LIST_ENDPOINT}) — "
                f"ETL_ORDERS_MAX_PAGES={pages_override} para todos, api_page por fila"
            )
        else:
            _log(
                f"\nDescarga validación Orders ({ORDERS_LIST_ENDPOINT}) — "
                f"paginas por cliente (default {DEFAULT_MAX_PAGES_PER_CLIENT}), api_page por fila"
            )
            _log(f"Plan paginas: {format_client_pages_plan(client_ids)}")
        _log(describe_etl_orders_date_range(
            api_date_params,
            use_date_filter=use_date_filter,
            months_back=months_back,
            mode=date_range_mode,
        ))
        _log(f"Clientes active='Y': {client_ids}\n")

        t_api = time.perf_counter()
        _log("Extrayendo órdenes de la API (misma llamada que sync_mintsoft_orders)…\n")
        raw_orders = fetch_orders_for_client_ids(
            client_ids,
            max_pages_per_client=int(pages_override) if pages_override else None,
            use_date_filter=use_date_filter,
            months_back=months_back,
            annotate_page=True,
            params=api_date_params,
        )
        timings["api"] = time.perf_counter() - t_api

        t_transform = time.perf_counter()
        detail_rows = build_orders_detail_records(raw_orders)
        client_shortname_lookup = load_mintsoft_client_shortname_lookup(engine)
        _log(f"Catálogo short_name (mintsoft_client): {len(client_shortname_lookup)} clientes")
        params = build_validation_params(
            detail_rows,
            validation_run_id=validation_run_id,
            client_shortname_lookup=client_shortname_lookup,
        )
        timings["transform"] = time.perf_counter() - t_transform

        page_summary = summarize_rows_by_page(params)
        _log(f"Órdenes API (cabeceras): {len(raw_orders):,}")
        _log(f"Filas detalle: {len(detail_rows):,}")
        _log(f"Filas a guardar: {len(params):,}")
        if page_summary:
            _log("Filas por api_page:")
            for page, count in page_summary.items():
                _log(f"  página {page}: {count:,}")

        _log(
            f"\nGuardando snapshot en mintsoft_orders_download_validation "
            f"(validation_run_id={validation_run_id})…\n"
        )
        t_db = time.perf_counter()
        try:
            rows_inserted = insert_validation_rows(params, eng=engine)
        except PartialValidationInsertError as partial_exc:
            register_etl_sync(
                PIPELINE_MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
                status="error",
                rows_upserted=partial_exc.rows_committed,
                error_message=str(partial_exc),
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            raise

        n_shortname_backfill = backfill_validation_client_short_names(engine)
        if n_shortname_backfill:
            _log(f"  Backfill client_short_name en validación: {n_shortname_backfill} fila(s)")

        timings["db"] = time.perf_counter() - t_db
        timings["total"] = time.perf_counter() - t0
        register_etl_sync(
            PIPELINE_MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
            status="success",
            rows_upserted=rows_inserted,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        _log(
            f"\nOK validación orders: {rows_inserted:,} filas "
            f"(run_id={validation_run_id})"
        )
        print_timing_breakdown(
            "sync_mintsoft_orders_download_validation",
            timings,
            _ORDERS_VALIDATION_TIMING_PHASES,
        )
        return rows_inserted
    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_ORDERS_DOWNLOAD_VALIDATION,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    run_sync()
