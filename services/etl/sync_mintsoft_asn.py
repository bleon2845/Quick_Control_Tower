"""
Sincroniza ``GET /api/ASN/List`` por cliente → ``mintsoft_asn_list``.

Solo clientes con ``mintsoft_client.active = 'Y'``.
La API devuelve como máximo ~100 ASN recientes por cliente; upsert sin borrar historial.
"""

from __future__ import annotations

import time
from typing import Any, Literal

import pandas as pd
from sqlalchemy import text

from services.api.asn_list import (
    ASN_LIST_ENDPOINT,
    build_asn_dataframes_from_asn_list,
    fetch_asn_list_for_client,
    get_asn_client_ids_from_db,
)
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.schema_bootstrap import ensure_mintsoft_asn_schema
from services.etl.mintsoft_asn_analytics_transform import refresh_mintsoft_asn_analytics
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ASN, register_etl_sync

ColType = Literal["text", "bool", "int", "numeric", "ts"]

# (columna SQL, clave payload normalizada, tipo)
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


def _detail_row_to_params(client_id: int, row: dict[str, Any]) -> dict[str, Any]:
    norm = _normalize_row_keys(row)
    req_id = norm.get("REQUESTED_CLIENT_ID") or norm.get("_REQUESTED_CLIENT_ID") or client_id
    norm["REQUESTED_CLIENT_ID"] = req_id

    asn_id = norm.get("ID")
    if asn_id is None:
        raise ValueError("Fila ASN sin ID de cabecera")

    raw_item_id = norm.get("ITEM_ID")
    if raw_item_id is None or (isinstance(raw_item_id, float) and pd.isna(raw_item_id)):
        asn_item_id = 0
    else:
        asn_item_id = int(raw_item_id)

    status = norm.get("ASNSTATUS_NAME") or norm.get("ASNSTATUS")
    if isinstance(status, dict):
        status = status.get("Name") or status.get("name")
    if status is not None:
        norm["ASNSTATUS_NAME"] = status

    params: dict[str, Any] = {
        "client_id": int(client_id),
        "asn_id": int(asn_id),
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
    INSERT INTO mintsoft_asn_list (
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


def upsert_asn_detail_rows(rows: list[dict[str, Any]]) -> int:
    n = 0
    with engine.begin() as conn:
        for row in rows:
            client_id = (
                row.get("REQUESTED_CLIENT_ID")
                or row.get("_REQUESTED_CLIENT_ID")
                or row.get("_requested_client_id")
            )
            if client_id is None:
                continue
            try:
                params = _detail_row_to_params(int(client_id), row)
            except (ValueError, TypeError):
                continue
            conn.execute(_UPSERT_SQL, params)
            n += 1
    return n


def sync_asn_for_client(client_id: int) -> tuple[int, int, int, float]:
    t_api = time.perf_counter()
    raw = fetch_asn_list_for_client(client_id)
    api_elapsed = time.perf_counter() - t_api
    tagged = [{**dict(a), "_requested_client_id": client_id} for a in raw]
    frames = build_asn_dataframes_from_asn_list(tagged)
    df_detail = frames["asn_detail"]

    if df_detail.empty:
        return len(raw), 0, 0, api_elapsed

    if "REQUESTED_CLIENT_ID" not in df_detail.columns:
        df_detail = df_detail.copy()
        df_detail["REQUESTED_CLIENT_ID"] = client_id

    with_items = 0
    if "ITEM_ID" in df_detail.columns:
        with_items = int(df_detail["ITEM_ID"].notna().sum())

    records = df_detail.to_dict(orient="records")
    upserted = upsert_asn_detail_rows(records)
    return len(raw), with_items, upserted, api_elapsed


def run_sync(*, triggered_by: str = "manual") -> int:
    total_upserted = 0
    total_api_elapsed = 0.0
    try:
        t0 = time.perf_counter()
        print("\nAsegurando esquema PostgreSQL (mintsoft_asn_list)…\n")
        ensure_mintsoft_asn_schema(engine)

        client_ids = get_asn_client_ids_from_db()
        if not client_ids:
            print(
                "No hay clientes activos (active='Y') en mintsoft_client. "
                "Ejecute: python -m services.etl.sync_mintsoft_clients"
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_ASN,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
            )
            return 0

        print(
            f"\nSincronizando ASN ({ASN_LIST_ENDPOINT}) para "
            f"{len(client_ids)} clientes activos…\n"
        )

        for client_id in client_ids:
            try:
                api_count, lines_with_items, upserted, api_elapsed = sync_asn_for_client(client_id)
                total_upserted += upserted
                total_api_elapsed += api_elapsed
                print(
                    f"  Cliente {client_id}: {api_count} ASN en API -> "
                    f"{lines_with_items} lineas con ITEM_ID -> {upserted} filas upsert; "
                    f"API {api_elapsed:.1f}s ({api_elapsed / 60:.2f} min)"
                )
            except Exception as exc:
                print(f"  Cliente {client_id}: ERROR — {exc}")

        register_etl_sync(
            PIPELINE_MINTSOFT_ASN,
            status="success",
            rows_upserted=total_upserted,
            triggered_by=triggered_by,
        )

        print("\nRefrescando mintsoft_asn_analytics…\n")
        n_analytics = refresh_mintsoft_asn_analytics(engine)

        print("\nRefrescando mintsoft_analysis_container…\n")
        from services.etl.mintsoft_container_analytics_transform import (
            refresh_mintsoft_analysis_container,
        )

        n_container = refresh_mintsoft_analysis_container(engine, verbose=True)

        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            n_table = conn.execute(text("SELECT count(*) FROM public.mintsoft_asn_list")).scalar()
        total_elapsed = time.perf_counter() - t0
        print(
            f"\nSYNC ASN OK — upsert filas: {total_upserted}; "
            f"total mintsoft_asn_list: {n_table}; "
            f"mintsoft_asn_analytics: {n_analytics}; "
            f"mintsoft_analysis_container: {n_container}; "
            f"API total {total_api_elapsed:.1f}s ({total_api_elapsed / 60:.2f} min); "
            f"total {total_elapsed:.1f}s ({total_elapsed / 60:.2f} min) "
            f"(base={db_name!r})"
        )
        try:
            from api.app.services.kpi.warm_cache import warm_kpi_caches
            from services.kpi_mv import refresh_kpi_materialized_views

            refresh_kpi_materialized_views()
            warm_kpi_caches(["inbound"])
            print("KPI inbound cache warmed.")
        except Exception as warm_exc:
            print(f"KPI warm cache skipped: {warm_exc}")
        return total_upserted

    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_ASN,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


if __name__ == "__main__":
    run_sync()
