"""
Descarga Mintsoft ASN a tabla plana de validación (``mintsoft_asn_download_validation``).

Misma extracción API que ``sync_mintsoft_asn`` (``BookedInStartInterval`` / ``BookedInEndInterval``, 5 días).
Cada corrida **reemplaza** el contenido de la tabla: TRUNCATE + INSERT del snapshot API.

- Sin ``row_payload``; columnas tipadas para filtrar en SQL (fechas, estado, PO, SKU).
- ``api_client_seq`` marca el orden de la llamada API por cliente (1..N).
- Insert por chunk con commit independiente y reintentos (RDS remoto).

- Solo filas con ``asn_status_name`` en BOOKEDIN, BOOKEDIN-PARTIAL, PARTIALLYBOOKED.

Variables (compartidas con ETL productivo ASN):
  ETL_ASN_DATE_RANGE=booked_in_interval|none|custom
  ETL_ASN_BOOKED_IN_DAYS=5
  ETL_ASN_CLIENT_IDS=42,52
  ETL_ASN_STATUS_ID=3

Uso:
  python scripts/sync_mintsoft_asn_download_validation.py
  python -m services.etl.sync_mintsoft_asn_download_validation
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

from services.api.asn_list import (
    ASN_LIST_ENDPOINT,
    build_asn_detail_records,
    describe_etl_asn_api_params,
    fetch_asn_for_client_ids,
    get_etl_asn_client_ids,
    resolve_etl_asn_api_params,
)
from services.constants.asn_constants import (
    ANALYTICS_ALLOWED_ASN_STATUS_LABELS,
    is_allowed_inbound_analytics_status,
)
from services.database import engine
from services.etl.mintsoft_client_shortname_lookup import (
    backfill_asn_validation_client_short_names,
    load_mintsoft_client_shortname_lookup,
    resolve_client_short_name,
)
from services.warehouse_schema_requirements import (
    MINTSOFT_ASN_DOWNLOAD_VALIDATION,
    require_warehouse_relations,
)
from services.etl.etl_timing import print_timing_breakdown
from services.etl.sync_run_log import (
    PIPELINE_MINTSOFT_ASN_DOWNLOAD_VALIDATION,
    register_etl_sync,
)

_INSERT_CHUNK_SIZE = int(os.environ.get("ETL_ASN_VALIDATION_INSERT_CHUNK", "250"))
_INSERT_MAX_RETRIES = int(os.environ.get("ETL_ASN_VALIDATION_INSERT_RETRIES", "3"))

_ASN_VALIDATION_TIMING_PHASES: tuple[tuple[str, str], ...] = (
    ("schema", "Esquema DDL"),
    ("api", "Extracción API"),
    ("transform", "Transform + mapeo validación"),
    ("db", "TRUNCATE + INSERT snapshot"),
)


class PartialAsnValidationInsertError(RuntimeError):
    """Fallo a mitad del insert; ``rows_committed`` filas ya persistidas."""

    def __init__(self, message: str, *, rows_committed: int) -> None:
        super().__init__(message)
        self.rows_committed = rows_committed


_TRUNCATE_SQL = text("TRUNCATE TABLE mintsoft_asn_download_validation")

_INSERT_SQL = text(
    """
    INSERT INTO mintsoft_asn_download_validation (
        validation_run_id,
        api_client_seq,
        client_id,
        asn_id,
        asn_item_id,
        po_reference,
        asn_status_id,
        asn_status_name,
        booked_in_date,
        estimated_delivery,
        estimated_time_to_dock,
        warehouse_booked_date,
        last_updated,
        goods_in_type,
        shipped,
        item_complete,
        mintsoft_clientid,
        client_short_name,
        requested_client_id,
        warehouse_id,
        warehouse_name,
        supplier,
        item_sku,
        item_name,
        quantity_expected,
        quantity_booked,
        quantity_received,
        downloaded_at
    )
    VALUES (
        :validation_run_id,
        :api_client_seq,
        :client_id,
        :asn_id,
        :asn_item_id,
        :po_reference,
        :asn_status_id,
        :asn_status_name,
        :booked_in_date,
        :estimated_delivery,
        :estimated_time_to_dock,
        :warehouse_booked_date,
        :last_updated,
        :goods_in_type,
        :shipped,
        :item_complete,
        :mintsoft_clientid,
        :client_short_name,
        :requested_client_id,
        :warehouse_id,
        :warehouse_name,
        :supplier,
        :item_sku,
        :item_name,
        :quantity_expected,
        :quantity_booked,
        :quantity_received,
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


def _coerce_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text_val = str(value).strip().lower()
    if text_val in ("true", "1", "y", "yes"):
        return True
    if text_val in ("false", "0", "n", "no"):
        return False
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
    """Reemplaza el snapshot: TRUNCATE + INSERT de ``params_list``."""
    db = eng or engine
    size = chunk_size if chunk_size is not None else _INSERT_CHUNK_SIZE
    retries = max_retries if max_retries is not None else _INSERT_MAX_RETRIES

    if not params_list:
        _log("  Sin filas API guardables — vaciando mintsoft_asn_download_validation (TRUNCATE)")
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
                    raise PartialAsnValidationInsertError(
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
    api_client_seq = _coerce_int(_pick(norm, "_API_CLIENT_SEQ", "API_CLIENT_SEQ"))
    if api_client_seq is None:
        return None

    client_id = _coerce_int(
        _pick(norm, "REQUESTED_CLIENT_ID", "_REQUESTED_CLIENT_ID")
    )
    asn_id = _coerce_int(_pick(norm, "ID"))
    if client_id is None or asn_id is None:
        return None

    asn_item_id = _coerce_int(_pick(norm, "ITEM_ID")) or 0

    status_raw = _pick(norm, "ASNSTATUS_NAME", "ASNSTATUS")
    if isinstance(status_raw, dict):
        status_name = status_raw.get("Name") or status_raw.get("name")
    else:
        status_name = status_raw

    if not is_allowed_inbound_analytics_status(status_name):
        return None

    resolved_short_name = resolve_client_short_name(
        client_id,
        _pick(norm, "CLIENTSHORTNAME", "CLIENT_SHORT_NAME"),
        lookup=lookup,
    )

    return {
        "validation_run_id": validation_run_id,
        "api_client_seq": api_client_seq,
        "client_id": client_id,
        "asn_id": asn_id,
        "asn_item_id": asn_item_id,
        "po_reference": _pick(norm, "POREFERENCE", "PO_REFERENCE"),
        "asn_status_id": _coerce_int(_pick(norm, "ASNSTATUSID", "ASNSTATUS_ID")),
        "asn_status_name": status_name,
        "booked_in_date": _coerce_timestamp(_pick(norm, "BOOKEDINDATE", "BOOKED_IN_DATE")),
        "estimated_delivery": _coerce_timestamp(
            _pick(norm, "ESTIMATEDDELIVERY", "ESTIMATED_DELIVERY")
        ),
        "estimated_time_to_dock": _coerce_timestamp(
            _pick(norm, "ESTIMATEDTIMETODOCK", "ESTIMATED_TIME_TO_DOCK")
        ),
        "warehouse_booked_date": _coerce_timestamp(
            _pick(norm, "WAREHOUSEBOOKEDDATE", "WAREHOUSE_BOOKED_DATE")
        ),
        "last_updated": _coerce_timestamp(_pick(norm, "LASTUPDATED", "LAST_UPDATED")),
        "goods_in_type": _pick(norm, "GOODSINTYPE", "GOODS_IN_TYPE"),
        "shipped": _coerce_bool(_pick(norm, "SHIPPED")),
        "item_complete": _coerce_bool(_pick(norm, "ITEM_COMPLETE")),
        "mintsoft_clientid": _coerce_int(_pick(norm, "MINTSOFTCLIENTID", "CLIENTID")),
        "client_short_name": resolved_short_name,
        "requested_client_id": client_id,
        "warehouse_id": _coerce_int(_pick(norm, "WAREHOUSEID", "WAREHOUSE_ID")),
        "warehouse_name": _pick(norm, "WAREHOUSE", "WAREHOUSE_NAME"),
        "supplier": _pick(norm, "SUPPLIER"),
        "item_sku": _pick(norm, "ITEM_SKU", "ITEMSKU"),
        "item_name": _pick(norm, "ITEM_NAME", "ITEMNAME"),
        "quantity_expected": _coerce_numeric(
            _pick(norm, "ITEM_QUANTITYEXPECTED", "ITEM_QUANTITY_EXPECTED")
        ),
        "quantity_booked": _coerce_numeric(
            _pick(norm, "ITEM_QUANTITYBOOKED", "ITEM_QUANTITY_BOOKED")
        ),
        "quantity_received": _coerce_numeric(
            _pick(norm, "ITEM_QUANTITYRECEIEVED", "ITEM_QUANTITY_RECEIVED")
        ),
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


def summarize_rows_by_client_seq(params: list[dict[str, Any]]) -> dict[int, int]:
    counts: dict[int, int] = {}
    for row in params:
        seq = int(row["api_client_seq"])
        counts[seq] = counts.get(seq, 0) + 1
    return dict(sorted(counts.items()))


def summarize_asn_headers(raw_asns: list[dict[str, Any]]) -> dict[int, int]:
    """ASN cabeceras por ``client_id`` (antes de expandir líneas)."""
    counts: dict[int, int] = {}
    for row in raw_asns:
        cid = row.get("_requested_client_id")
        if cid is None:
            continue
        counts[int(cid)] = counts.get(int(cid), 0) + 1
    return dict(sorted(counts.items()))


def run_sync(*, triggered_by: str = "manual") -> int:
    batch_id = uuid4()
    validation_run_id = uuid4()
    timings: dict[str, float] = {}
    try:
        t0 = time.perf_counter()

        t_phase = time.perf_counter()
        _log("Asegurando esquema mintsoft_asn_download_validation…")
        require_warehouse_relations(engine, MINTSOFT_ASN_DOWNLOAD_VALIDATION)
        timings["schema"] = time.perf_counter() - t_phase

        client_ids = get_etl_asn_client_ids()
        if not client_ids:
            _log(
                "No hay clientes activos (active='Y') en mintsoft_client. "
                "Ejecute: python -m services.etl.sync_mintsoft_clients"
            )
            register_etl_sync(
                PIPELINE_MINTSOFT_ASN_DOWNLOAD_VALIDATION,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            return 0

        api_params, api_mode = resolve_etl_asn_api_params()

        _log(
            f"\nDescarga validación ASN ({ASN_LIST_ENDPOINT}) — "
            f"1 llamada por cliente, api_client_seq por fila"
        )
        _log(describe_etl_asn_api_params(api_params, mode=api_mode))
        _log(
            "Estados guardados: "
            + ", ".join(ANALYTICS_ALLOWED_ASN_STATUS_LABELS)
        )
        _log(f"Clientes: {client_ids}\n")

        _log("Extrayendo ASN de la API (misma llamada que sync_mintsoft_asn)…\n")
        t_api = time.perf_counter()
        raw_asns = fetch_asn_for_client_ids(
            client_ids,
            params=api_params or None,
            annotate_client_seq=True,
        )
        timings["api"] = time.perf_counter() - t_api

        t_transform = time.perf_counter()
        detail_rows = build_asn_detail_records(raw_asns)
        client_shortname_lookup = load_mintsoft_client_shortname_lookup(engine)
        _log(f"Catálogo short_name (mintsoft_client): {len(client_shortname_lookup)} clientes")
        params = build_validation_params(
            detail_rows,
            validation_run_id=validation_run_id,
            client_shortname_lookup=client_shortname_lookup,
        )
        timings["transform"] = time.perf_counter() - t_transform

        header_summary = summarize_asn_headers(raw_asns)
        seq_summary = summarize_rows_by_client_seq(params)
        _log(f"ASN API (cabeceras): {len(raw_asns):,}")
        if header_summary:
            _log("ASN cabeceras por client_id:")
            for client_id, count in header_summary.items():
                _log(f"  cliente {client_id}: {count:,}")
        _log(f"Filas detalle API: {len(detail_rows):,}")
        _log(
            f"Filas con estado permitido: {len(params):,} "
            f"(omitidas por estado u otros filtros: {len(detail_rows) - len(params):,})"
        )
        if seq_summary:
            _log("Filas por api_client_seq:")
            for seq, count in seq_summary.items():
                client_id = client_ids[seq - 1] if seq - 1 < len(client_ids) else "?"
                _log(f"  seq {seq} (cliente {client_id}): {count:,}")

        _log(
            f"\nGuardando snapshot en mintsoft_asn_download_validation "
            f"(validation_run_id={validation_run_id})…\n"
        )
        t_db = time.perf_counter()
        try:
            rows_inserted = insert_validation_rows(params, eng=engine)
        except PartialAsnValidationInsertError as partial_exc:
            register_etl_sync(
                PIPELINE_MINTSOFT_ASN_DOWNLOAD_VALIDATION,
                status="error",
                rows_upserted=partial_exc.rows_committed,
                error_message=str(partial_exc),
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            raise

        n_shortname_backfill = backfill_asn_validation_client_short_names(engine)
        if n_shortname_backfill:
            _log(f"  Backfill client_short_name en validación ASN: {n_shortname_backfill} fila(s)")

        timings["db"] = time.perf_counter() - t_db
        timings["total"] = time.perf_counter() - t0
        register_etl_sync(
            PIPELINE_MINTSOFT_ASN_DOWNLOAD_VALIDATION,
            status="success",
            rows_upserted=rows_inserted,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        _log(
            f"\nOK validación ASN: {rows_inserted:,} filas "
            f"(run_id={validation_run_id})"
        )
        print_timing_breakdown(
            "sync_mintsoft_asn_download_validation",
            timings,
            _ASN_VALIDATION_TIMING_PHASES,
        )
        return rows_inserted
    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_ASN_DOWNLOAD_VALIDATION,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    run_sync()
