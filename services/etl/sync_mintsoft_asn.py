"""
Sincroniza ``GET /api/ASN/List`` por cliente → ``raw.mintsoft_asn`` + ``staging.mintsoft_asn_line``.

Solo clientes con ``mintsoft_client.active = 'Y'``.
Filtro API por defecto: ``BookedInStartInterval`` / ``BookedInEndInterval`` (5 días, 00:00 UTC → ahora).
Upsert incremental: solo filas nuevas o con cambio de ``asn_status_name``; chunks de 250.

``ETL_ASN_DATE_RANGE=none`` — sin filtro BookedIn (legacy ~100 ASN recientes).
Diagnóstico: ``python -m services.etl.sync_mintsoft_asn_download_validation``
"""

from __future__ import annotations

import os
import time
from typing import Any, Literal
from uuid import uuid4

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from services.api.asn_list import (
    ASN_LIST_ENDPOINT,
    build_asn_dataframes_from_asn_list,
    describe_etl_asn_api_params,
    fetch_asn_list_for_client,
    get_etl_asn_client_ids,
    resolve_etl_asn_api_params,
)
from services.database import engine
from services.etl.etl_timing import format_seconds, print_timing_breakdown
from services.etl.json_safe import dumps_jsonb
from services.etl.mintsoft_asn_analytics_transform import refresh_mintsoft_asn_analytics
from services.warehouse_schema_requirements import MINTSOFT_ASN, require_warehouse_relations
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ASN, register_etl_sync

ColType = Literal["text", "bool", "int", "numeric", "ts"]

_PAYLOAD_COLUMN_SPECS: list[tuple[str, str, ColType]] = [
    ("shipped", "SHIPPED", "bool"),
    ("mintsoft_clientid", "CLIENTID", "int"),
    ("comments", "COMMENTS", "text"),
    ("item_ean", "ITEM_EAN", "text"),
    ("item_sku", "ITEM_SKU", "text"),
    ("item_upc", "ITEM_UPC", "text"),
    ("quantity", "QUANTITY", "numeric"),
    ("supplier", "SUPPLIER", "text"),
    ("item_name", "ITEM_NAME", "text"),
    ("item_asnid", "ITEM_ASNID", "int"),
    ("asnstatusid", "ASNSTATUSID", "int"),
    ("goodsintype", "GOODSINTYPE", "text"),
    ("hourslogged", "HOURSLOGGED", "numeric"),
    ("po_reference", "POREFERENCE", "text"),
    ("warehouseid", "WAREHOUSEID", "int"),
    ("asnstatus_id", "ASNSTATUS_ID", "int"),
    ("booked_in_date", "BOOKEDINDATE", "ts"),
    ("item_onorder", "ITEM_ONORDER", "numeric"),
    ("item_comments", "ITEM_COMMENTS", "text"),
    ("item_complete", "ITEM_COMPLETE", "bool"),
    ("asn_status_name", "ASNSTATUS_NAME", "text"),
    ("item_productid", "ITEM_PRODUCTID", "int"),
    ("client_short_name", "CLIENTSHORTNAME", "text"),
    ("item_ssccnumber", "ITEM_SSCCNUMBER", "text"),
    ("productsupplier", "PRODUCTSUPPLIER", "text"),
    ("asnstatus_colour", "ASNSTATUS_COLOUR", "text"),
    ("item_lastupdated", "ITEM_LASTUPDATED", "ts"),
    ("estimated_delivery", "ESTIMATEDDELIVERY", "ts"),
    ("item_sourcelineid", "ITEM_SOURCELINEID", "text"),
    ("last_updated", "LASTUPDATED", "ts"),
    ("lastupdatedbyuser", "LASTUPDATEDBYUSER", "text"),
    ("productsupplierid", "PRODUCTSUPPLIERID", "int"),
    ("item_hasexpirydate", "ITEM_HASEXPIRYDATE", "bool"),
    ("estimatedtimetodock", "ESTIMATEDTIMETODOCK", "ts"),
    ("item_hasbatchnumber", "ITEM_HASBATCHNUMBER", "bool"),
    ("item_quantitybooked", "ITEM_QUANTITYBOOKED", "numeric"),
    ("requested_client_id", "REQUESTED_CLIENT_ID", "int"),
    ("warehousebookeddate", "WAREHOUSEBOOKEDDATE", "ts"),
    ("asnstatus_textcolour", "ASNSTATUS_TEXTCOLOUR", "text"),
    ("item_hasserialnumber", "ITEM_HASSERIALNUMBER", "bool"),
    ("item_productimageurl", "ITEM_PRODUCTIMAGEURL", "text"),
    ("asnstatus_lastupdated", "ASNSTATUS_LASTUPDATED", "ts"),
    ("item_quantityexpected", "ITEM_QUANTITYEXPECTED", "numeric"),
    ("item_lastupdatedbyuser", "ITEM_LASTUPDATEDBYUSER", "text"),
    ("item_quantityreceieved", "ITEM_QUANTITYRECEIEVED", "numeric"),
    ("asnstatus_lastupdatedbyuser", "ASNSTATUS_LASTUPDATEDBYUSER", "text"),
    ("warehouse_name", "WAREHOUSE", "text"),
]

_DATA_COLS = [c[0] for c in _PAYLOAD_COLUMN_SPECS]

_UPSERT_CHUNK_SIZE = int(os.environ.get("ETL_ASN_UPSERT_CHUNK", "250"))
_UPSERT_MAX_RETRIES = int(os.environ.get("ETL_ASN_UPSERT_RETRIES", "3"))

_RAW_UPSERT_SQL = text(
    """
    INSERT INTO raw.mintsoft_asn (source, external_id, client_id, payload)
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

class RawStoreError(RuntimeError):
    """Falló el guardado en ``raw.mintsoft_asn``. Aborta la corrida (no se ignora)."""


_ASN_TIMING_PHASES: tuple[tuple[str, str], ...] = (
    ("schema", "Esquema"),
    ("api", "Extracción API (suma clientes)"),
    ("raw", "Upsert raw.mintsoft_asn"),
    ("transform", "Transform DataFrames"),
    ("list_upsert", "Upsert staging.mintsoft_asn_line"),
    ("analytics", "Refresh analytics.asn_line"),
    ("pallets", "PalletSizes / qty_pallets"),
    ("materialized_views", "Refresh MVs / capas mensuales"),
    ("warm_cache", "Warm cache inbound"),
)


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
    return ts.to_pydatetime()


def _coerce_bool(val: object) -> object:
    val = _sql_value(val)
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    s = str(val).strip().lower()
    if s in ("true", "1", "y", "yes"):
        return True
    if s in ("false", "0", "n", "no"):
        return False
    return None


def _coerce_int(val: object) -> object:
    val = _sql_value(val)
    if val is None:
        return None
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _coerce_numeric(val: object) -> object:
    val = _sql_value(val)
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _coerce_column(val: object, col_type: ColType) -> object:
    if col_type == "bool":
        return _coerce_bool(val)
    if col_type == "int":
        return _coerce_int(val)
    if col_type == "numeric":
        return _coerce_numeric(val)
    if col_type == "ts":
        return _parse_timestamptz(val)
    return _sql_value(val)


def _normalize_row_keys(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in row.items():
        col = str(key).strip().replace(".", "_").upper()
        out[col] = value
    return out


def _normalize_status(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("Name") or value.get("name")
    text_val = str(value).strip()
    return text_val.upper() if text_val else None


def _row_asn_key(norm: dict[str, Any]) -> tuple[int, int] | None:
    asn_id = norm.get("ID")
    if asn_id is None:
        return None
    raw_item_id = norm.get("ITEM_ID")
    if raw_item_id is None or (isinstance(raw_item_id, float) and pd.isna(raw_item_id)):
        asn_item_id = 0
    else:
        asn_item_id = int(raw_item_id)
    return int(asn_id), asn_item_id


def _detail_row_to_params(client_id: int, row: dict[str, Any]) -> dict[str, Any]:
    norm = _normalize_row_keys(row)
    req_id = norm.get("REQUESTED_CLIENT_ID") or norm.get("_REQUESTED_CLIENT_ID") or client_id
    norm["REQUESTED_CLIENT_ID"] = req_id

    key = _row_asn_key(norm)
    if key is None:
        raise ValueError("Fila ASN sin ID de cabecera")
    asn_id, asn_item_id = key

    status = norm.get("ASNSTATUS_NAME") or norm.get("ASNSTATUS")
    if isinstance(status, dict):
        status = status.get("Name") or status.get("name")
    if status is not None:
        norm["ASNSTATUS_NAME"] = status

    params: dict[str, Any] = {
        "client_id": int(client_id),
        "asn_id": asn_id,
        "asn_item_id": asn_item_id,
        "row_payload": dumps_jsonb(norm),
    }

    for sql_col, payload_key, col_type in _PAYLOAD_COLUMN_SPECS:
        params[sql_col] = _coerce_column(norm.get(payload_key), col_type)

    return params


def _build_upsert_sql() -> text:
    insert_cols = ["client_id", "asn_id", "asn_item_id", *_DATA_COLS, "row_payload"]
    placeholders = [f":{c}" for c in insert_cols[:-1]] + ["CAST(:row_payload AS jsonb)"]
    insert_cols_sql = ", ".join(insert_cols)
    placeholders_sql = ", ".join(placeholders)
    updates = ",\n        ".join(f"{c} = EXCLUDED.{c}" for c in _DATA_COLS)
    return text(
        f"""
    INSERT INTO staging.mintsoft_asn_line (
        {insert_cols_sql},
        api_last_seen_at, db_updated_at
    )
    VALUES (
        {placeholders_sql},
        now(), now()
    )
    ON CONFLICT (client_id, asn_id, asn_item_id)
    DO UPDATE SET
        {updates},
        row_payload = EXCLUDED.row_payload,
        api_last_seen_at = now(),
        db_updated_at = now()
    """
    )


_UPSERT_SQL = _build_upsert_sql()


def _prepare_upsert_connection(conn) -> None:
    conn.execute(text("SET lock_timeout = '120s'"))
    conn.execute(text("SET statement_timeout = '600s'"))


def _execute_upsert_chunks(params_list: list[dict[str, Any]], *, label: str) -> int:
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
                    conn.execute(_UPSERT_SQL, chunk)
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


def _load_existing_asn_statuses(
    client_id: int,
    asn_ids: list[int],
) -> dict[tuple[int, int], str | None]:
    if not asn_ids:
        return {}
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT asn_id, asn_item_id, asn_status_name
                FROM staging.mintsoft_asn_line
                WHERE client_id = :cid
                  AND asn_id = ANY(:asn_ids)
                """
            ),
            {"cid": client_id, "asn_ids": asn_ids},
        ).fetchall()
    result: dict[tuple[int, int], str | None] = {}
    for asn_id, asn_item_id, status_name in rows:
        result[(int(asn_id), int(asn_item_id))] = _normalize_status(status_name)
    return result


def _row_needs_upsert(
    row: dict[str, Any],
    *,
    existing: dict[tuple[int, int], str | None],
) -> bool:
    norm = _normalize_row_keys(row)
    key = _row_asn_key(norm)
    if key is None:
        return False
    if key not in existing:
        return True
    new_status = _normalize_status(norm.get("ASNSTATUS_NAME") or norm.get("ASNSTATUS"))
    return existing[key] != new_status


def upsert_asn_detail_rows(
    rows: list[dict[str, Any]],
    *,
    client_id: int | None = None,
) -> tuple[int, int]:
    """
    Upsert incremental por estado.

    Returns:
        ``(upserted, skipped_unchanged)``
    """
    params_list: list[dict[str, Any]] = []
    asn_ids: set[int] = set()

    for row in rows:
        cid = (
            client_id
            or row.get("REQUESTED_CLIENT_ID")
            or row.get("_REQUESTED_CLIENT_ID")
            or row.get("_requested_client_id")
        )
        if cid is None:
            continue
        norm = _normalize_row_keys(row)
        key = _row_asn_key(norm)
        if key is not None:
            asn_ids.add(key[0])

    resolved_client = int(client_id) if client_id is not None else None
    if resolved_client is None and rows:
        first_cid = (
            rows[0].get("REQUESTED_CLIENT_ID")
            or rows[0].get("_REQUESTED_CLIENT_ID")
            or rows[0].get("_requested_client_id")
        )
        resolved_client = int(first_cid) if first_cid is not None else None

    existing: dict[tuple[int, int], str | None] = {}
    if resolved_client is not None:
        existing = _load_existing_asn_statuses(resolved_client, sorted(asn_ids))

    skipped = 0
    for row in rows:
        cid = (
            client_id
            or row.get("REQUESTED_CLIENT_ID")
            or row.get("_REQUESTED_CLIENT_ID")
            or row.get("_requested_client_id")
        )
        if cid is None:
            continue
        if not _row_needs_upsert(row, existing=existing):
            skipped += 1
            continue
        try:
            params_list.append(_detail_row_to_params(int(cid), row))
        except (ValueError, TypeError):
            continue

    if not params_list:
        return 0, skipped

    upserted = _execute_upsert_chunks(params_list, label="ASN lines")
    return upserted, skipped


def upsert_raw_mintsoft_asn(
    asns: list[dict[str, Any]],
    *,
    client_id: int,
) -> int:
    """Guarda la última versión del payload ASN en ``raw.mintsoft_asn``. Falla la corrida si falla."""
    params_list: list[dict[str, Any]] = []
    for asn in asns:
        row = dict(asn)
        asn_id = row.get("ID")
        if asn_id is None:
            asn_id = row.get("Id") or row.get("id")
        if asn_id is None:
            continue
        params_list.append(
            {
                "external_id": str(asn_id),
                "client_id": client_id,
                "payload": dumps_jsonb(row),
            }
        )
    if not params_list:
        return 0
    try:
        with engine.begin() as conn:
            conn.execute(_RAW_UPSERT_SQL, params_list)
    except Exception as exc:
        raise RawStoreError(
            f"raw.mintsoft_asn: no se pudo guardar el cliente {client_id}: {exc}"
        ) from exc
    return len(params_list)


def sync_asn_for_client(
    client_id: int,
    *,
    api_params: dict[str, Any] | None = None,
) -> tuple[int, int, int, int, float, float, float, float]:
    """
    Returns:
        api_count, lines_with_items, upserted, skipped,
        api_elapsed, raw_elapsed, transform_elapsed, db_elapsed
    """
    t_api = time.perf_counter()
    raw = fetch_asn_list_for_client(client_id, params=api_params)
    api_elapsed = time.perf_counter() - t_api

    t_raw = time.perf_counter()
    upsert_raw_mintsoft_asn(raw, client_id=client_id)
    raw_elapsed = time.perf_counter() - t_raw

    t_transform = time.perf_counter()
    tagged = [{**dict(a), "_requested_client_id": client_id} for a in raw]
    frames = build_asn_dataframes_from_asn_list(tagged)
    df_detail = frames["asn_detail"]
    transform_elapsed = time.perf_counter() - t_transform

    if df_detail.empty:
        return len(raw), 0, 0, 0, api_elapsed, raw_elapsed, transform_elapsed, 0.0

    if "REQUESTED_CLIENT_ID" not in df_detail.columns:
        df_detail = df_detail.copy()
        df_detail["REQUESTED_CLIENT_ID"] = client_id

    with_items = 0
    if "ITEM_ID" in df_detail.columns:
        with_items = int(df_detail["ITEM_ID"].notna().sum())

    records = df_detail.to_dict(orient="records")
    t_db = time.perf_counter()
    upserted, skipped = upsert_asn_detail_rows(records, client_id=client_id)
    db_elapsed = time.perf_counter() - t_db
    return (
        len(raw),
        with_items,
        upserted,
        skipped,
        api_elapsed,
        raw_elapsed,
        transform_elapsed,
        db_elapsed,
    )


def run_sync(*, triggered_by: str = "manual") -> int:
    batch_id = uuid4()
    total_upserted = 0
    total_skipped = 0
    timings: dict[str, float] = {}
    try:
        t0 = time.perf_counter()

        t_phase = time.perf_counter()
        _log("\nAsegurando esquema PostgreSQL (mintsoft_asn_list)…\n")
        require_warehouse_relations(engine, MINTSOFT_ASN)
        timings["schema"] = time.perf_counter() - t_phase

        client_ids = get_etl_asn_client_ids()
        if not client_ids:
            _log(
                "No hay clientes activos (active='Y') en mintsoft_client. "
                "Ejecute: python -m services.etl.sync_mintsoft_clients"
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_ASN,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            return 0

        api_params, api_mode = resolve_etl_asn_api_params()
        n_clients = len(client_ids)

        _log(
            f"\nSincronizando ASN ({ASN_LIST_ENDPOINT}) para "
            f"{n_clients} clientes activos…\n"
        )
        _log(describe_etl_asn_api_params(api_params, mode=api_mode))
        _log(
            f"Upsert incremental (nuevo o cambio estado); chunks de {_UPSERT_CHUNK_SIZE}\n"
        )
        _log(f"Clientes: {client_ids}\n")

        total_api_elapsed = 0.0
        total_raw_elapsed = 0.0
        total_transform_elapsed = 0.0
        total_db_elapsed = 0.0

        for idx, client_id in enumerate(client_ids, start=1):
            try:
                (
                    api_count,
                    lines_with_items,
                    upserted,
                    skipped,
                    api_elapsed,
                    raw_elapsed,
                    transform_elapsed,
                    db_elapsed,
                ) = sync_asn_for_client(client_id, api_params=api_params or None)
                total_upserted += upserted
                total_skipped += skipped
                total_api_elapsed += api_elapsed
                total_raw_elapsed += raw_elapsed
                total_transform_elapsed += transform_elapsed
                total_db_elapsed += db_elapsed
                _log(
                    f"  [{idx}/{n_clients}] Cliente {client_id}: {api_count} ASN en API -> "
                    f"{lines_with_items} lineas con ITEM_ID -> {upserted} upsert, "
                    f"{skipped} sin cambio; "
                    f"API {format_seconds(api_elapsed)} | "
                    f"raw {format_seconds(raw_elapsed)} | "
                    f"transform {format_seconds(transform_elapsed)} | "
                    f"BD {format_seconds(db_elapsed)}"
                )
            except RawStoreError:
                _log(f"  [{idx}/{n_clients}] Cliente {client_id}: ERROR guardando raw")
                raise
            except Exception as exc:
                # Error de API u otro fallo de un cliente: se registra y sigue con los demás.
                _log(f"  [{idx}/{n_clients}] Cliente {client_id}: ERROR — {exc}")

        timings["api"] = total_api_elapsed
        timings["raw"] = total_raw_elapsed
        timings["transform"] = total_transform_elapsed
        timings["list_upsert"] = total_db_elapsed

        register_etl_sync(
            PIPELINE_MINTSOFT_ASN,
            status="success",
            rows_upserted=total_upserted,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )

        _log(
            f"\nList sync OK — upsert: {total_upserted}; omitidas (mismo estado): {total_skipped}; "
            f"API {format_seconds(total_api_elapsed)} + "
            f"transform {format_seconds(total_transform_elapsed)} + "
            f"BD {format_seconds(total_db_elapsed)}\n"
        )

        t_phase = time.perf_counter()
        _log("Refrescando mintsoft_asn_analytics…\n")
        n_analytics = refresh_mintsoft_asn_analytics(engine)
        timings["analytics"] = time.perf_counter() - t_phase

        # PalletSizes / qty_pallets se calcula desde Finances Settings
        # (Product/List de clientes grandes puede colgar el cron ASN).
        timings["pallets"] = 0.0

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_table = conn.execute(
                text("SELECT count(*) FROM staging.mintsoft_asn_line")
            ).scalar()

        t_phase = time.perf_counter()
        try:
            from api.app.services.kpi.warm_cache import warm_kpi_caches
            from services.kpi_mv import refresh_kpi_materialized_views

            _log("Actualizando capas mensuales inbound…\n")
            refresh_kpi_materialized_views(inbound_verbose=True)
            timings["materialized_views"] = time.perf_counter() - t_phase

            t_warm = time.perf_counter()
            warm_kpi_caches(["inbound"])
            timings["warm_cache"] = time.perf_counter() - t_warm
            _log("KPI inbound cache warmed.")
        except Exception as warm_exc:
            timings["materialized_views"] = timings.get("materialized_views", 0.0)
            timings["warm_cache"] = 0.0
            _log(f"KPI warm cache skipped: {warm_exc}")

        timings["total"] = time.perf_counter() - t0
        _log(
            f"\nSYNC ASN OK — upsert filas: {total_upserted}; omitidas: {total_skipped}; "
            f"total staging.mintsoft_asn_line: {n_table}; "
            f"insertadas en analytics.asn_line: {n_analytics} "
            f"(base={db_name!r})"
        )
        print_timing_breakdown("sync_mintsoft_asn", timings, _ASN_TIMING_PHASES)
        return total_upserted

    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_ASN,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    import os

    run_sync(triggered_by=os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual")
