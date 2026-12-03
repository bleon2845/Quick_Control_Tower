"""
Sincroniza ``GET /api/Order/List`` → ``staging.mintsoft_order_line`` (+ namevalues).

``IncludeOrderItems``, páginas por cliente (default 3), filtro ``SinceDespatchDate``/``ToDespatchDate`` ayer → hoy (UTC).
Clientes desde ``mintsoft_client`` con ``active='Y'``.
Upsert con columnas denormalizadas + insert de filas nuevas en ``analytics.order_line``
(DESPATCHED recientes desde list; historial conservado, sin UPDATE ni DELETE).

``ETL_ORDERS_DATE_RANGE=none`` — sin filtro de fecha (como Outbound).
``ETL_ORDERS_DATE_RANGE=months`` + ``ETL_ORDERS_MONTHS_BACK`` — ventana en meses.
"""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from services.api.orders_list import (
    DEFAULT_MAX_PAGES_PER_CLIENT,
    ORDERS_LIST_ENDPOINT,
    build_orders_dataframes_from_order_list,
    describe_etl_orders_date_range,
    fetch_orders_for_client_ids,
    format_client_pages_plan,
    get_etl_order_client_ids,
    resolve_etl_orders_date_range,
)
from services.constants.order_constants import ORDER_STATUS_BY_ID
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.mintsoft_client_shortname_lookup import (
    backfill_orders_list_client_short_names,
    load_mintsoft_client_shortname_lookup,
    resolve_client_short_name,
)
from qct.modules.warehouse.infrastructure.raw_store import RawStoreError
from services.etl.mintsoft_orders_analytics_transform import refresh_mintsoft_orders_analytics
from services.etl.etl_timing import format_seconds, print_timing_breakdown
from services.warehouse_schema_requirements import MINTSOFT_ORDERS, require_warehouse_relations
from services.etl.sync_run_log import (
    PIPELINE_MINTSOFT_ORDERS,
    PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
    register_etl_sync,
)

ColType = Literal["text", "int", "numeric", "ts"]

_PAYLOAD_COLUMN_SPECS: list[tuple[str, str, ColType]] = [
    ("order_number", "ORDERNUMBER", "text"),
    ("order_status_id", "ORDERSTATUSID", "int"),
    ("order_status_name", "ORDER_STATUS_NAME", "text"),
    ("order_date", "ORDERDATE", "ts"),
    ("despatch_date", "DESPATCHDATE", "ts"),
    ("required_despatch_date", "REQUIREDDESPATCHDATE", "ts"),
    ("picking_finish_time", "PICKINGFINISHTIME", "ts"),
    ("mintsoft_clientid", "CLIENTID", "int"),
    ("client_short_name", "CLIENTSHORTNAME", "text"),
    ("requested_client_id", "REQUESTED_CLIENT_ID", "int"),
    ("channel_name", "CHANNEL_NAME", "text"),
    ("warehouse_id", "WAREHOUSEID", "int"),
    ("external_order_reference", "EXTERNALORDERREFERENCE", "text"),
    ("firstname", "FIRSTNAME", "text"),
    ("company_name", "COMPANYNAME", "text"),
    ("postcode", "POSTCODE", "text"),
    ("town", "TOWN", "text"),
    ("item_sku", "ITEM_SKU", "text"),
    ("item_quantity", "ITEM_QUANTITY", "numeric"),
    ("item_productid", "ITEM_PRODUCTID", "int"),
    ("courier_service_id", "COURIERSERVICEID", "int"),
    ("total_items", "TOTALITEMS", "numeric"),
]

_DATA_COLS = [c[0] for c in _PAYLOAD_COLUMN_SPECS]

# JSONB grande por fila: lotes pequeños + commit por chunk evitan cortes en PostgreSQL remoto.
_UPSERT_CHUNK_SIZE = int(os.environ.get("ETL_ORDERS_UPSERT_CHUNK", "250"))
_UPSERT_MAX_RETRIES = int(os.environ.get("ETL_ORDERS_UPSERT_RETRIES", "3"))

_RAW_UPSERT_SQL = text(
    """
    INSERT INTO raw.mintsoft_order (source, external_id, client_id, payload)
    VALUES (
        'mintsoft',
        :external_id,
        :client_id,
        CAST(:payload AS jsonb)
    )
    ON CONFLICT (source, external_id)
    DO UPDATE SET
        client_id = EXCLUDED.client_id,
        payload = EXCLUDED.payload,
        ingested_at = now()
    """
)

_ORDERS_TIMING_PHASES: tuple[tuple[str, str], ...] = (
    ("schema", "Esquema"),
    ("api", "Extracción API"),
    ("raw", "Upsert raw.mintsoft_order"),
    ("transform", "Transform DataFrames"),
    ("list_upsert", "Upsert staging.mintsoft_order_line + namevalues"),
    ("analytics", "Refresh analytics.order_line"),
    ("materialized_views", "Refresh MVs / capas mensuales"),
)


def _pick(norm: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = norm.get(key)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return None


def _coerce_int(val: object) -> object:
    if val is None:
        return None
    try:
        if isinstance(val, float) and pd.isna(val):
            return None
    except TypeError:
        pass
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _coerce_numeric(val: object) -> object:
    if val is None:
        return None
    try:
        if isinstance(val, float) and pd.isna(val):
            return None
    except TypeError:
        pass
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_timestamptz(val: object) -> object:
    if val is None:
        return None
    try:
        if isinstance(val, float) and pd.isna(val):
            return None
    except TypeError:
        pass
    if isinstance(val, datetime):
        return val.replace(microsecond=0)
    ts = pd.to_datetime(val, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().replace(microsecond=0)


def _coerce_column(val: object, col_type: ColType) -> object:
    if col_type == "int":
        return _coerce_int(val)
    if col_type == "numeric":
        return _coerce_numeric(val)
    if col_type == "ts":
        return _parse_timestamptz(val)
    val_out = val
    if val_out is None:
        return None
    try:
        if pd.isna(val_out):
            return None
    except TypeError:
        pass
    return val_out


def _resolve_order_status_name(norm: dict[str, Any]) -> object:
    name = _pick(norm, "ORDER_STATUS_NAME", "ORDERSTATUSNAME", "ORDERSTATUS")
    if name is not None:
        return str(name).strip().upper()
    status_id = _coerce_int(_pick(norm, "ORDERSTATUSID", "ORDER_STATUS_ID"))
    if status_id is not None:
        return ORDER_STATUS_BY_ID.get(int(status_id))
    return None


def _build_upsert_list_sql() -> text:
    insert_cols = ["client_id", "order_id", "order_item_id", *_DATA_COLS, "row_payload"]
    placeholders = [f":{c}" for c in insert_cols[:-1]] + ["CAST(:row_payload AS jsonb)"]
    insert_cols_sql = ", ".join(insert_cols)
    placeholders_sql = ", ".join(placeholders)
    updates = ",\n        ".join(f"{c} = EXCLUDED.{c}" for c in _DATA_COLS)
    return text(
        f"""
    INSERT INTO staging.mintsoft_order_line (
        {insert_cols_sql},
        api_last_seen_at, db_updated_at
    )
    VALUES (
        {placeholders_sql},
        now(), now()
    )
    ON CONFLICT (client_id, order_id, order_item_id)
    DO UPDATE SET
        {updates},
        row_payload = EXCLUDED.row_payload,
        api_last_seen_at = now(),
        db_updated_at = now()
    """
    )


_UPSERT_LIST_SQL = _build_upsert_list_sql()

_UPSERT_NAMEVALUES_SQL = text(
    """
    INSERT INTO staging.mintsoft_order_namevalue (
        client_id, order_id, namevalues_payload,
        api_last_seen_at, db_updated_at
    )
    VALUES (
        :client_id, :order_id, CAST(:namevalues_payload AS jsonb),
        now(), now()
    )
    ON CONFLICT (client_id, order_id)
    DO UPDATE SET
        namevalues_payload = EXCLUDED.namevalues_payload,
        api_last_seen_at = now(),
        db_updated_at = now()
    """
)


def _log(msg: str) -> None:
    print(msg, flush=True)


def _normalize_row_keys(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in row.items():
        col = str(key).strip().replace(".", "_").upper()
        out[col] = value
    return out


def _detail_row_to_params(
    client_id: int,
    row: dict[str, Any],
    *,
    client_shortname_lookup: dict[int, str] | None = None,
) -> dict[str, Any] | None:
    lookup = client_shortname_lookup or {}
    norm = _normalize_row_keys(row)
    req_id = norm.get("REQUESTED_CLIENT_ID") or norm.get("_REQUESTED_CLIENT_ID") or client_id
    norm["REQUESTED_CLIENT_ID"] = req_id

    order_id = norm.get("ID")
    if order_id is None:
        return None

    raw_item_id = norm.get("ITEM_ID")
    if raw_item_id is None or (isinstance(raw_item_id, float) and pd.isna(raw_item_id)):
        order_item_id = 0
    else:
        order_item_id = int(raw_item_id)

    resolved_client_id = int(req_id)
    status_name = _resolve_order_status_name(norm)
    if status_name is not None:
        norm["ORDER_STATUS_NAME"] = status_name

    api_short_name = _pick(norm, "CLIENTSHORTNAME", "CLIENT_SHORT_NAME")
    resolved_short_name = resolve_client_short_name(
        resolved_client_id,
        api_short_name,
        lookup=lookup,
    )
    if resolved_short_name:
        norm["CLIENTSHORTNAME"] = resolved_short_name

    params: dict[str, Any] = {
        "client_id": resolved_client_id,
        "order_id": int(order_id),
        "order_item_id": order_item_id,
        "row_payload": dumps_jsonb(norm),
    }

    for sql_col, payload_key, col_type in _PAYLOAD_COLUMN_SPECS:
        if sql_col == "order_status_name":
            params[sql_col] = status_name
            continue
        if sql_col == "requested_client_id":
            params[sql_col] = resolved_client_id
            continue
        if sql_col == "client_short_name":
            params[sql_col] = resolved_short_name
            continue
        if sql_col == "picking_finish_time":
            raw = _pick(
                norm,
                "PICKINGFINISHTIME_EFFECTIVE",
                "PICKINGFINISHTIME",
                "PICKING_FINISH_TIME",
            )
            params[sql_col] = _coerce_column(raw, col_type)
            continue
        if sql_col == "channel_name":
            raw = _pick(norm, "CHANNEL_NAME", "CHANNEL")
            params[sql_col] = _coerce_column(raw, col_type)
            continue
        params[sql_col] = _coerce_column(norm.get(payload_key), col_type)

    return params


def _prepare_upsert_connection(conn) -> None:
    conn.execute(text("SET lock_timeout = '120s'"))
    conn.execute(text("SET statement_timeout = '600s'"))


def _execute_upsert_chunks(
    sql,
    params_list: list[dict[str, Any]],
    *,
    label: str,
) -> int:
    """Upsert con commit por chunk y reintentos ante cortes de conexión."""
    if not params_list:
        return 0

    total = len(params_list)
    n_chunks = (total + _UPSERT_CHUNK_SIZE - 1) // _UPSERT_CHUNK_SIZE
    upserted = 0

    for chunk_idx, start in enumerate(range(0, total, _UPSERT_CHUNK_SIZE), start=1):
        chunk = params_list[start : start + _UPSERT_CHUNK_SIZE]
        for attempt in range(1, _UPSERT_MAX_RETRIES + 1):
            try:
                with engine.begin() as conn:
                    _prepare_upsert_connection(conn)
                    conn.execute(sql, chunk)
                break
            except OperationalError as exc:
                if attempt >= _UPSERT_MAX_RETRIES:
                    raise
                wait_s = min(2.0 * attempt, 10.0)
                _log(
                    f"  Chunk {chunk_idx}/{n_chunks} failed ({exc.__class__.__name__}); "
                    f"retry {attempt}/{_UPSERT_MAX_RETRIES} in {wait_s:.0f}s…"
                )
                time.sleep(wait_s)

        upserted += len(chunk)
        if n_chunks > 1 and (chunk_idx % 10 == 0 or chunk_idx == n_chunks):
            _log(f"  Upserted {upserted:,}/{total:,} {label} ({chunk_idx}/{n_chunks} chunks)")

    return upserted


def upsert_order_detail_rows(
    rows: list[dict[str, Any]],
    *,
    client_shortname_lookup: dict[int, str] | None = None,
) -> int:
    lookup = client_shortname_lookup
    if lookup is None:
        lookup = load_mintsoft_client_shortname_lookup(engine)

    params_list: list[dict[str, Any]] = []
    for row in rows:
        client_id = (
            row.get("REQUESTED_CLIENT_ID")
            or row.get("_REQUESTED_CLIENT_ID")
            or row.get("_requested_client_id")
        )
        if client_id is None:
            continue
        params = _detail_row_to_params(
            int(client_id),
            row,
            client_shortname_lookup=lookup,
        )
        if params is not None:
            params_list.append(params)

    if not params_list:
        return 0

    return _execute_upsert_chunks(_UPSERT_LIST_SQL, params_list, label="order lines")


def upsert_order_namevalue_rows(df_order_namevalues: pd.DataFrame) -> int:
    if df_order_namevalues is None or df_order_namevalues.empty:
        return 0

    df = df_order_namevalues.copy()
    df.columns = [str(c).strip().replace(".", "_").upper() for c in df.columns]
    if "REQUESTED_CLIENT_ID" not in df.columns or "ORDER_ID" not in df.columns:
        return 0

    params_list: list[dict[str, Any]] = []
    for (client_id, order_id), group in df.groupby(["REQUESTED_CLIENT_ID", "ORDER_ID"], dropna=False):
        if client_id is None or order_id is None:
            continue
        try:
            cid = int(client_id)
            oid = int(order_id)
        except (TypeError, ValueError):
            continue
        records = group.to_dict(orient="records")
        clean = [_normalize_row_keys(r) for r in records]
        params_list.append(
            {
                "client_id": cid,
                "order_id": oid,
                "namevalues_payload": dumps_jsonb(clean),
            }
        )

    if not params_list:
        return 0

    return _execute_upsert_chunks(
        _UPSERT_NAMEVALUES_SQL,
        params_list,
        label="namevalue orders",
    )


def _count_orders_per_client(
    raw_orders: list[dict[str, Any]],
    client_ids: list[int],
) -> dict[int, int]:
    counts = {cid: 0 for cid in client_ids}
    for order in raw_orders:
        cid = order.get("_requested_client_id")
        if cid is not None:
            counts[int(cid)] = counts.get(int(cid), 0) + 1
    return counts


def upsert_raw_mintsoft_order(orders: list[dict[str, Any]]) -> int:
    """Guarda la última versión del payload en ``raw.mintsoft_order``. Falla la corrida si falla."""
    params_list: list[dict[str, Any]] = []
    for order in orders:
        row = dict(order)
        order_id = row.get("ID")
        if order_id is None:
            order_id = row.get("Id") or row.get("id")
        if order_id is None:
            continue
        client_id = row.get("_requested_client_id")
        if client_id is None:
            client_id = row.get("ClientId") or row.get("CLIENTID")
        try:
            cid = int(client_id) if client_id is not None else None
        except (TypeError, ValueError):
            cid = None
        clean = {k: v for k, v in row.items() if not str(k).startswith("_")}
        params_list.append(
            {
                "external_id": str(order_id),
                "client_id": cid,
                "payload": dumps_jsonb(clean),
            }
        )
    if not params_list:
        return 0
    try:
        with engine.begin() as conn:
            conn.execute(_RAW_UPSERT_SQL, params_list)
    except Exception as exc:
        raise RawStoreError(f"raw.mintsoft_order: no se pudo guardar: {exc}") from exc
    return len(params_list)


def run_sync(*, triggered_by: str = "manual") -> int:
    batch_id = uuid4()
    total_upserted = 0
    timings: dict[str, float] = {}
    try:
        t0 = time.perf_counter()

        t_phase = time.perf_counter()
        _log("\nAsegurando esquema PostgreSQL (staging.mintsoft_order_line)…\n")
        require_warehouse_relations(engine, MINTSOFT_ORDERS)
        timings["schema"] = time.perf_counter() - t_phase

        client_ids = get_etl_order_client_ids()
        if not client_ids:
            _log(
                "No hay clientes activos (active='Y') en mintsoft_client. "
                "Ejecute: python -m services.etl.sync_mintsoft_clients"
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_ORDERS,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            return 0

        date_range_mode = os.environ.get("ETL_ORDERS_DATE_RANGE", "yesterday_today").strip().lower()
        api_date_params, use_date_filter, months_back, date_range_mode = resolve_etl_orders_date_range(
            date_range_mode=date_range_mode,
        )
        pages_override = os.environ.get("ETL_ORDERS_MAX_PAGES", "").strip()
        pages_plan = format_client_pages_plan(client_ids)

        n_clients = len(client_ids)
        if pages_override:
            _log(
                f"\nSincronizando Orders ({ORDERS_LIST_ENDPOINT}) — "
                f"ETL_ORDERS_MAX_PAGES={pages_override} para todos los clientes, "
                f"IncludeOrderItems=True"
            )
        else:
            _log(
                f"\nSincronizando Orders ({ORDERS_LIST_ENDPOINT}) — "
                f"paginas por cliente (default {DEFAULT_MAX_PAGES_PER_CLIENT}), "
                f"IncludeOrderItems=True"
            )
            _log(f"Plan paginas: {pages_plan}")
        _log(describe_etl_orders_date_range(
            api_date_params,
            use_date_filter=use_date_filter,
            months_back=months_back,
            mode=date_range_mode,
        ))
        _log(f"Clientes active='Y': {client_ids}\n")

        t_api = time.perf_counter()
        _log("Extrayendo ordenes de la API (un cliente tras otro)…\n")
        raw_orders = fetch_orders_for_client_ids(
            client_ids,
            max_pages_per_client=int(pages_override) if pages_override else None,
            use_date_filter=use_date_filter,
            months_back=months_back,
            params=api_date_params,
        )
        api_elapsed = time.perf_counter() - t_api
        timings["api"] = api_elapsed

        order_counts = _count_orders_per_client(raw_orders, client_ids)
        for idx, client_id in enumerate(client_ids, start=1):
            n_orders = order_counts.get(client_id, 0)
            if n_orders == 0:
                _log(f"  [{idx}/{n_clients}] Cliente {client_id}: sin ordenes")
            else:
                _log(f"  [{idx}/{n_clients}] Cliente {client_id}: {n_orders} orders API")

        _log(f"\nAPI lista en {format_seconds(api_elapsed)} — guardando raw…\n")
        t_raw = time.perf_counter()
        n_raw = upsert_raw_mintsoft_order(raw_orders)
        timings["raw"] = time.perf_counter() - t_raw
        _log(f"raw.mintsoft_order upsert: {n_raw} órdenes\n")

        _log(f"Transformando {len(raw_orders)} ordenes…\n")
        t_transform = time.perf_counter()
        frames = build_orders_dataframes_from_order_list(raw_orders)
        df_detail = frames["orders_detail"]
        df_namevalues = frames["order_namevalues"]
        timings["transform"] = time.perf_counter() - t_transform

        records = df_detail.to_dict(orient="records") if not df_detail.empty else []
        _log(
            f"Upsert {len(records)} lineas en staging.mintsoft_order_line "
            f"(chunks de {_UPSERT_CHUNK_SIZE})…\n"
        )
        t_db = time.perf_counter()
        client_shortname_lookup = load_mintsoft_client_shortname_lookup(engine)
        _log(f"Catálogo short_name (mintsoft_client): {len(client_shortname_lookup)} clientes")
        total_upserted = upsert_order_detail_rows(
            records,
            client_shortname_lookup=client_shortname_lookup,
        )
        n_namevalues = upsert_order_namevalue_rows(df_namevalues)
        n_shortname_backfill = backfill_orders_list_client_short_names(engine)
        if n_shortname_backfill:
            _log(f"  Backfill client_short_name en list: {n_shortname_backfill} fila(s)")
        db_elapsed = time.perf_counter() - t_db
        timings["list_upsert"] = db_elapsed

        register_etl_sync(
            PIPELINE_MINTSOFT_ORDERS,
            status="success",
            rows_upserted=total_upserted,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )

        _log(
            f"\nList sync OK — lineas: {total_upserted}; "
            f"namevalues orders: {n_namevalues}; "
            f"API {format_seconds(api_elapsed)} + "
            f"transform {format_seconds(timings['transform'])} + "
            f"BD {format_seconds(db_elapsed)}\n"
        )
        t_phase = time.perf_counter()
        _log("Refrescando analytics.order_line…\n")
        try:
            n_analytics = refresh_mintsoft_orders_analytics(engine, verbose=True)
            register_etl_sync(
                PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
                status="success",
                rows_upserted=n_analytics,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
        except Exception as analytics_exc:
            register_etl_sync(
                PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
                status="error",
                error_message=str(analytics_exc),
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            raise

        timings["analytics"] = time.perf_counter() - t_phase

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_table = conn.execute(
                text("SELECT count(*) FROM staging.mintsoft_order_line")
            ).scalar()
            n_analytics_table = conn.execute(
                text("SELECT count(*) FROM analytics.order_line")
            ).scalar()

        t_phase = time.perf_counter()
        try:
            from services.kpi_mv import refresh_kpi_materialized_views

            _log("Actualizando capas mensuales outbound + inbound…\n")
            refresh_kpi_materialized_views(outbound_verbose=True)
            timings["materialized_views"] = time.perf_counter() - t_phase
        except Exception as warm_exc:
            timings["materialized_views"] = timings.get("materialized_views", 0.0)
            _log(f"KPI monthly layers skipped: {warm_exc}")

        timings["total"] = time.perf_counter() - t0
        _log(
            f"\nSYNC ORDERS OK — upsert: {total_upserted}; "
            f"analytics: {n_analytics}; "
            f"list: {n_table}; analytics: {n_analytics_table} (base={db_name!r})"
        )
        print_timing_breakdown("sync_mintsoft_orders", timings, _ORDERS_TIMING_PHASES)
        return total_upserted

    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_ORDERS,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    run_sync()
