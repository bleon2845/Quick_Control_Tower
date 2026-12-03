"""
Sincroniza ``GET /api/Order/List`` → ``analytics.overview_order_line`` (Operational Overview).

Columnas: CLIENT_ID, ORDER_ID, ORDER_ITEM_ID (PK), CLIENTSHORTNAME, ORDERNUMBER,
ORDER_STATUS_NAME, ITEM_SKU (cuenta por orden), ITEM_QUANTITY (suma por orden),
ATNEWDATE, ORDERDATE, PICKINGSTARTTIME, PICKINGFINISHTIME, PICKINGUSER,
REQUIREDDELIVERYDATE, REQUIREDDESPATCHDATE, DESPATCHDATE, DESPATCHEDBYUSER, LASTUPDATED.

Filtro ``SinceDate`` / ``ToDate`` (15 días). Clientes: ``mintsoft_client`` con ``active = 'Y'``.
API: excluye órdenes ya en ``staging.mintsoft_order_line``.
Analytics: ``DESPATCHDATE`` del día de ejecución (zona ``America/Bogota`` por defecto),
complementa órdenes despachadas hoy aunque ya estén en ``staging.mintsoft_order_line``.
Uso:
  python scripts/sync_mintsoft_orders_new.py
  python -m services.etl.sync_mintsoft_orders_new
"""

from __future__ import annotations

import json
import os
import time
from datetime import date, datetime
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.api.orders_list import (
    DEFAULT_MAX_PAGES_PER_CLIENT,
    ORDERS_LIST_ENDPOINT,
    build_orders_dataframes_from_order_list,
    describe_operational_overview_date_range,
    fetch_orders_for_client_ids,
    format_client_pages_plan,
    get_operational_overview_client_ids,
    orders_operational_overview_date_params,
)
from services.constants.order_constants import ORDER_STATUS_BY_ID
from services.database import engine
from services.etl.etl_timing import print_timing_breakdown
from services.etl.mintsoft_client_shortname_lookup import (
    load_mintsoft_client_shortname_lookup,
    resolve_client_short_name,
)
from services.warehouse_schema_requirements import (
    MINTSOFT_ORDERS,
    MINTSOFT_ORDERS_NEW,
    require_warehouse_relations,
)
from services.etl.sync_run_log import (
    PIPELINE_MINTSOFT_ORDERS_NEW,
    begin_etl_sync,
    finish_etl_sync,
)
from services.operational_overview_metrics import (
    enrich_orders_new_records,
    _mintsoft_wall_clock,
)

_INSERT_CHUNK_SIZE = int(os.environ.get("ETL_ORDERS_NEW_INSERT_CHUNK", "250"))
_INSERT_MAX_RETRIES = int(os.environ.get("ETL_ORDERS_NEW_INSERT_RETRIES", "5"))
_CLEAR_MAX_RETRIES = int(os.environ.get("ETL_ORDERS_NEW_CLEAR_RETRIES", "8"))
_CLEAR_LOCK_TIMEOUT = os.environ.get("ETL_ORDERS_NEW_CLEAR_LOCK_TIMEOUT", "300s")

_ORDERS_NEW_COLUMNS: tuple[str, ...] = (
    "CLIENT_ID",
    "ORDER_ID",
    "ORDER_ITEM_ID",
    "CLIENTSHORTNAME",
    "ORDERNUMBER",
    "ORDER_STATUS_NAME",
    "ITEM_SKU",
    "ITEM_QUANTITY",
    "ATNEWDATE",
    "ORDERDATE",
    "PICKINGSTARTTIME",
    "PICKINGFINISHTIME",
    "PICKINGUSER",
    "REQUIREDDELIVERYDATE",
    "REQUIREDDESPATCHDATE",
    "DESPATCHDATE",
    "DESPATCHEDBYUSER",
    "LASTUPDATED",
    "WAITINGTIME",
    "PICKINGTIME",
    "PACKINGTIME",
    "PRIORITY",
)

_ORDERS_NEW_TIMING_PHASES: tuple[tuple[str, str], ...] = (
    ("schema", "Esquema DDL"),
    ("api", "Extracción API"),
    ("transform", "Transform + mapeo API"),
    ("aggregate", "Resumen por orden (API)"),
    ("filter", "Excluir órdenes en staging.mintsoft_order_line"),
    ("analytics", "Carga analytics (despacho hoy)"),
    ("db", "Vaciar tabla + INSERT snapshot"),
)
_NAMEVALUE_ALIASES: dict[str, tuple[str, ...]] = {
    "PICKINGSTARTTIME": ("PICKINGSTARTTIME",),
    "PICKINGFINISHTIME": ("PICKINGFINISHTIME",),
    "PICKINGUSER": ("PICKINGUSER",),
    "DESPATCHEDBYUSER": ("DESPATCHEDBYUSER", "DESPATCHBYUSER"),
}


class PartialOrdersNewInsertError(RuntimeError):
    """Fallo a mitad del insert; ``rows_committed`` filas ya persistidas."""

    def __init__(self, message: str, *, rows_committed: int) -> None:
        super().__init__(message)
        self.rows_committed = rows_committed


_TRUNCATE_SQL = text("TRUNCATE TABLE analytics.overview_order_line")
_DELETE_SQL = text("DELETE FROM analytics.overview_order_line")

_INSERT_COLS_SQL = ", ".join(f'"{col}"' for col in _ORDERS_NEW_COLUMNS)
_INSERT_PARAMS_SQL = ", ".join(f":{col.lower()}" for col in _ORDERS_NEW_COLUMNS)

_INSERT_SQL = text(
    f"""
    INSERT INTO analytics.overview_order_line ({_INSERT_COLS_SQL})
    VALUES ({_INSERT_PARAMS_SQL})
    """
)

_SELECT_ANALYTICS_DESPATCH_TODAY_SQL = text(
    """
    SELECT
        client_id,
        order_id,
        order_item_id,
        client_shortname,
        order_number,
        order_status_name,
        order_date,
        despatch_date,
        required_despatch_date,
        picking_finish_time,
        item_sku,
        item_quantity,
        analytics_row
    FROM analytics.order_line
    WHERE client_id = ANY(:client_ids)
      AND despatch_date IS NOT NULL
      AND (despatch_date AT TIME ZONE :business_tz)::date = :run_date
    ORDER BY client_id, order_id, order_item_id
    """
)


def _log(msg: str) -> None:
    print(msg, flush=True)


def operational_overview_timezone() -> ZoneInfo:
    """Zona para ``DESPATCHDATE`` del día. Override: ``ETL_ORDERS_NEW_TIMEZONE``."""
    tz_name = os.environ.get("ETL_ORDERS_NEW_TIMEZONE", "America/New_York").strip()
    return ZoneInfo(tz_name)


def operational_overview_run_date() -> date:
    """Fecha calendario de ejecución en zona operativa. Override: ``ETL_ORDERS_NEW_RUN_DATE``."""
    tz = operational_overview_timezone()
    raw = os.environ.get("ETL_ORDERS_NEW_RUN_DATE", "").strip()
    if raw:
        return date.fromisoformat(raw)
    return datetime.now(tz).date()


def _merge_analytics_record(record: dict[str, Any]) -> dict[str, Any]:
    """Combina columnas SQL + ``analytics_row`` (misma lógica que outbound KPI)."""
    raw = record.get("analytics_row")
    if isinstance(raw, str):
        try:
            row = json.loads(raw)
        except json.JSONDecodeError:
            row = {}
    elif isinstance(raw, dict):
        row = dict(raw)
    else:
        row = {}

    overlay = {
        "CLIENTSHORTNAME": record.get("client_shortname"),
        "ORDERNUMBER": record.get("order_number"),
        "ORDER_STATUS_NAME": record.get("order_status_name"),
        "ORDERDATE": record.get("order_date"),
        "DESPATCHDATE": record.get("despatch_date"),
        "REQUIREDDESPATCHDATE": record.get("required_despatch_date"),
        "PICKINGFINISHTIME": record.get("picking_finish_time"),
        "ITEM_SKU": record.get("item_sku"),
        "ITEM_QUANTITY": record.get("item_quantity"),
    }
    for key, value in overlay.items():
        if value is not None:
            row[key] = value
    return row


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
        return _mintsoft_wall_clock(value.replace(microsecond=0))
    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return _mintsoft_wall_clock(value.floor("s").to_pydatetime())
    text_val = str(value).strip()
    if not text_val:
        return None
    parsed = pd.to_datetime(text_val, errors="coerce")
    if pd.isna(parsed):
        return None
    return _mintsoft_wall_clock(parsed.floor("s").to_pydatetime())


def _resolve_order_status_name(norm: dict[str, Any]) -> str | None:
    name = _pick(norm, "ORDER_STATUS_NAME", "ORDERSTATUSNAME", "ORDERSTATUS")
    if name is not None:
        return str(name).strip().upper()
    status_id = _coerce_int(_pick(norm, "ORDERSTATUSID", "ORDER_STATUS_ID"))
    if status_id is not None:
        return ORDER_STATUS_BY_ID.get(int(status_id))
    return None


def _prepare_insert_connection(conn) -> None:
    conn.execute(text("SET lock_timeout = '120s'"))
    conn.execute(text("SET statement_timeout = '600s'"))


def _use_truncate_for_clear() -> bool:
    return os.environ.get("ETL_ORDERS_NEW_USE_TRUNCATE", "false").lower() in (
        "1",
        "true",
        "yes",
        "y",
    )


def _clear_snapshot_table(
    conn,
    *,
    use_truncate: bool,
) -> None:
    conn.execute(text(f"SET lock_timeout = '{_CLEAR_LOCK_TIMEOUT}'"))
    conn.execute(text("SET statement_timeout = '600s'"))
    if use_truncate:
        conn.execute(_TRUNCATE_SQL)
    else:
        conn.execute(_DELETE_SQL)


def _clear_snapshot_with_retries(
    db: Engine,
    *,
    max_retries: int | None = None,
) -> None:
    """Vacía la tabla antes del insert (DELETE por defecto; compatible con lecturas)."""
    retries = max_retries if max_retries is not None else _CLEAR_MAX_RETRIES
    use_truncate = _use_truncate_for_clear()
    mode = "TRUNCATE" if use_truncate else "DELETE"

    for attempt in range(1, retries + 1):
        try:
            with db.begin() as conn:
                _clear_snapshot_table(conn, use_truncate=use_truncate)
            return
        except OperationalError as exc:
            if attempt >= retries:
                raise RuntimeError(
                    f"No se pudo vaciar analytics.overview_order_line ({mode}) tras {retries} "
                    f"intentos. Cierre consultas abiertas sobre la tabla (pgAdmin, BI, etc.). "
                    f"Detalle: {exc}"
                ) from exc
            wait_s = min(3.0 * attempt, 30.0)
            _log(
                f"  Vaciar tabla ({mode}) bloqueado ({exc.__class__.__name__}); "
                f"retry {attempt}/{retries} en {wait_s:.0f}s…"
            )
            time.sleep(wait_s)


def build_namevalue_lookup(
    df_order_namevalues: pd.DataFrame,
) -> dict[tuple[int, int], dict[str, str]]:
    """Mapa ``(client_id, order_id)`` → ``{NAME: VALUE}`` en mayúsculas."""
    lookup: dict[tuple[int, int], dict[str, str]] = {}
    if df_order_namevalues is None or df_order_namevalues.empty:
        return lookup

    for row in df_order_namevalues.to_dict(orient="records"):
        norm = _normalize_row_keys(row)
        client_id = _coerce_int(
            _pick(norm, "REQUESTED_CLIENT_ID", "_REQUESTED_CLIENT_ID")
        )
        order_id = _coerce_int(_pick(norm, "ORDER_ID", "ORDERID", "ID"))
        name = _pick(norm, "NAME")
        value = _pick(norm, "VALUE")
        if client_id is None or order_id is None or name is None:
            continue
        key = (client_id, order_id)
        lookup.setdefault(key, {})[str(name).upper().strip()] = (
            str(value).strip() if value is not None else ""
        )
    return lookup


def build_namevalue_last_updated_lookup(
    df_order_namevalues: pd.DataFrame,
) -> dict[tuple[int, int], datetime]:
    """``(client_id, order_id)`` → máximo ``LASTUPDATED`` entre sus namevalues."""
    lookup: dict[tuple[int, int], datetime] = {}
    if df_order_namevalues is None or df_order_namevalues.empty:
        return lookup

    for row in df_order_namevalues.to_dict(orient="records"):
        norm = _normalize_row_keys(row)
        client_id = _coerce_int(
            _pick(norm, "REQUESTED_CLIENT_ID", "_REQUESTED_CLIENT_ID")
        )
        order_id = _coerce_int(_pick(norm, "ORDER_ID", "ORDERID", "ID"))
        if client_id is None or order_id is None:
            continue
        ts = _coerce_timestamp(_pick(norm, "LASTUPDATED", "LAST_UPDATED"))
        if ts is None:
            continue
        key = (client_id, order_id)
        current = lookup.get(key)
        if current is None or ts > current:
            lookup[key] = ts
    return lookup


def _resolve_last_updated(
    norm: dict[str, Any],
    *,
    client_id: int,
    order_id: int,
    namevalue_last_updated: dict[tuple[int, int], datetime],
) -> datetime | None:
    """Cabecera API → namevalues (max) → línea ítem."""
    header = _coerce_timestamp(
        _pick(norm, "LASTUPDATED", "LAST_UPDATED", "LASTUPDATEDON")
    )
    if header is not None:
        return header
    from_nv = namevalue_last_updated.get((client_id, order_id))
    if from_nv is not None:
        return from_nv
    return _coerce_timestamp(_pick(norm, "ITEM_LASTUPDATED", "ITEM_LAST_UPDATED"))


def _namevalue_ts(
    lookup: dict[tuple[int, int], dict[str, str]],
    client_id: int,
    order_id: int,
    field: str,
) -> datetime | None:
    bucket = lookup.get((client_id, order_id), {})
    for alias in _NAMEVALUE_ALIASES.get(field, (field,)):
        raw = bucket.get(alias.upper())
        if raw:
            return _coerce_timestamp(raw)
    return None


def _namevalue_text(
    lookup: dict[tuple[int, int], dict[str, str]],
    client_id: int,
    order_id: int,
    field: str,
) -> str | None:
    bucket = lookup.get((client_id, order_id), {})
    for alias in _NAMEVALUE_ALIASES.get(field, (field,)):
        raw = bucket.get(alias.upper())
        if raw is not None and str(raw).strip():
            return str(raw).strip()
    return None


def _row_primary_key(norm: dict[str, Any]) -> tuple[int, int, int] | None:
    client_id = _coerce_int(
        _pick(norm, "REQUESTED_CLIENT_ID", "_REQUESTED_CLIENT_ID")
    )
    order_id = _coerce_int(_pick(norm, "ID"))
    if client_id is None or order_id is None:
        return None
    order_item_id = _coerce_int(_pick(norm, "ITEM_ID")) or 0
    return client_id, order_id, order_item_id


def detail_row_to_params(
    row: dict[str, Any],
    *,
    namevalue_lookup: dict[tuple[int, int], dict[str, str]],
    namevalue_last_updated: dict[tuple[int, int], datetime],
    client_shortname_lookup: dict[int, str] | None = None,
) -> dict[str, Any] | None:
    lookup = client_shortname_lookup or {}
    norm = _normalize_row_keys(row)
    pk = _row_primary_key(norm)
    if pk is None:
        return None

    client_id, order_id, order_item_id = pk
    resolved_short_name = resolve_client_short_name(
        client_id,
        _pick(norm, "CLIENTSHORTNAME", "CLIENT_SHORT_NAME"),
        lookup=lookup,
    )

    picking_start = _namevalue_ts(
        namevalue_lookup, client_id, order_id, "PICKINGSTARTTIME"
    ) or _coerce_timestamp(_pick(norm, "PICKINGSTARTTIME", "PICKING_START_TIME"))
    picking_finish = _namevalue_ts(
        namevalue_lookup, client_id, order_id, "PICKINGFINISHTIME"
    ) or _coerce_timestamp(
        _pick(norm, "PICKINGFINISHTIME", "PICKINGFINISHTIME_EFFECTIVE", "PICKING_FINISH_TIME")
    )

    record = {
        "client_id": client_id,
        "order_id": order_id,
        "order_item_id": order_item_id,
        "clientshortname": resolved_short_name,
        "ordernumber": _pick(norm, "ORDERNUMBER", "ORDER_NUMBER"),
        "order_status_name": _resolve_order_status_name(norm),
        "item_sku": _pick(norm, "ITEM_SKU", "ITEMSKU"),
        "item_quantity": _coerce_numeric(_pick(norm, "ITEM_QUANTITY", "ITEMQUANTITY")),
        "atnewdate": _coerce_timestamp(_pick(norm, "ATNEWDATE", "AT_NEW_DATE")),
        "orderdate": _coerce_timestamp(_pick(norm, "ORDERDATE", "ORDER_DATE")),
        "pickingstarttime": picking_start,
        "pickingfinishtime": picking_finish,
        "pickinguser": _namevalue_text(
            namevalue_lookup, client_id, order_id, "PICKINGUSER"
        )
        or _pick(norm, "PICKINGUSER", "PICKING_USER"),
        "requireddeliverydate": _coerce_timestamp(
            _pick(norm, "REQUIREDDELIVERYDATE", "REQUIRED_DELIVERY_DATE")
        ),
        "requireddespatchdate": _coerce_timestamp(
            _pick(norm, "REQUIREDDESPATCHDATE", "REQUIRED_DESPATCH_DATE")
        ),
        "despatchdate": _coerce_timestamp(_pick(norm, "DESPATCHDATE", "DESPATCH_DATE")),
        "despatchedbyuser": _namevalue_text(
            namevalue_lookup, client_id, order_id, "DESPATCHEDBYUSER"
        )
        or _pick(norm, "DESPATCHEDBYUSER", "DESPATCHBYUSER"),
        "lastupdated": _resolve_last_updated(
            norm,
            client_id=client_id,
            order_id=order_id,
            namevalue_last_updated=namevalue_last_updated,
        ),
    }
    return record


def build_insert_params(
    detail_rows: list[dict[str, Any]],
    *,
    namevalue_lookup: dict[tuple[int, int], dict[str, str]],
    namevalue_last_updated: dict[tuple[int, int], datetime],
    client_shortname_lookup: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    params: list[dict[str, Any]] = []
    for row in detail_rows:
        record = detail_row_to_params(
            row,
            namevalue_lookup=namevalue_lookup,
            namevalue_last_updated=namevalue_last_updated,
            client_shortname_lookup=client_shortname_lookup,
        )
        if record is not None:
            params.append(record)
    return params


def aggregate_orders_summary(params_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Una fila por orden: ``ITEM_SKU`` = cuenta de SKUs/líneas, ``ITEM_QUANTITY`` = suma.
    ``ORDER_ITEM_ID`` = 0. Resto de columnas de cabecera (primera fila del grupo).
    """
    if not params_list:
        return []

    groups: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for row in params_list:
        key = (int(row["client_id"]), int(row["order_id"]))
        groups.setdefault(key, []).append(row)

    aggregated: list[dict[str, Any]] = []
    for (client_id, order_id), rows in sorted(groups.items()):
        base = dict(rows[0])
        base["client_id"] = client_id
        base["order_id"] = order_id
        base["order_item_id"] = 0

        sku_count = 0
        qty_sum = 0.0
        has_qty = False
        for row in rows:
            sku = row.get("item_sku")
            if sku is not None and str(sku).strip():
                sku_count += 1
            qty = row.get("item_quantity")
            if qty is not None:
                try:
                    qty_sum += float(qty)
                    has_qty = True
                except (TypeError, ValueError):
                    pass

        last_updates = [r["lastupdated"] for r in rows if r.get("lastupdated")]
        if last_updates:
            base["lastupdated"] = max(last_updates)

        base["item_sku"] = sku_count
        base["item_quantity"] = qty_sum if has_qty else None
        aggregated.append(base)

    return aggregated


def analytics_record_to_params(record: dict[str, Any]) -> dict[str, Any] | None:
    """Mapea una línea de ``analytics.order_line`` al formato de inserción."""
    client_id = _coerce_int(record.get("client_id"))
    order_id = _coerce_int(record.get("order_id"))
    if client_id is None or order_id is None:
        return None

    order_item_id = _coerce_int(record.get("order_item_id")) or 0
    merged = _merge_analytics_record(record)
    norm = _normalize_row_keys(merged)

    picking_finish = _coerce_timestamp(
        _pick(
            norm,
            "PICKINGFINISHTIME_EFFECTIVE",
            "PICKINGFINISHTIME",
            "PICKING_FINISH_TIME",
        )
    )

    return {
        "client_id": client_id,
        "order_id": order_id,
        "order_item_id": order_item_id,
        "clientshortname": _pick(norm, "CLIENTSHORTNAME", "CLIENT_SHORT_NAME"),
        "ordernumber": _pick(norm, "ORDERNUMBER", "ORDER_NUMBER"),
        "order_status_name": _resolve_order_status_name(norm),
        "item_sku": _pick(norm, "ITEM_SKU", "ITEMSKU"),
        "item_quantity": _coerce_numeric(_pick(norm, "ITEM_QUANTITY", "ITEMQUANTITY")),
        "atnewdate": _coerce_timestamp(_pick(norm, "ATNEWDATE", "AT_NEW_DATE")),
        "orderdate": _coerce_timestamp(_pick(norm, "ORDERDATE", "ORDER_DATE")),
        "pickingstarttime": _coerce_timestamp(
            _pick(norm, "PICKINGSTARTTIME", "PICKING_START_TIME")
        ),
        "pickingfinishtime": picking_finish,
        "pickinguser": _pick(norm, "PICKINGUSER", "PICKING_USER"),
        "requireddeliverydate": _coerce_timestamp(
            _pick(norm, "REQUIREDDELIVERYDATE", "REQUIRED_DELIVERY_DATE")
        ),
        "requireddespatchdate": _coerce_timestamp(
            _pick(norm, "REQUIREDDESPATCHDATE", "REQUIRED_DESPATCH_DATE")
        ),
        "despatchdate": _coerce_timestamp(_pick(norm, "DESPATCHDATE", "DESPATCH_DATE")),
        "despatchedbyuser": _pick(norm, "DESPATCHEDBYUSER", "DESPATCHBYUSER"),
        "lastupdated": _coerce_timestamp(
            _pick(norm, "LASTUPDATED", "LAST_UPDATED", "LASTUPDATEDON")
        ),
    }


def load_analytics_params_for_despatch_date(
    client_ids: list[int],
    run_date: date,
    *,
    business_tz: str | None = None,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    """Líneas analytics con ``DESPATCHDATE`` en ``run_date`` (solo fecha, zona operativa)."""
    if not client_ids:
        return []

    tz_name = business_tz or str(operational_overview_timezone())
    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(
            _SELECT_ANALYTICS_DESPATCH_TODAY_SQL,
            {
                "client_ids": client_ids,
                "run_date": run_date,
                "business_tz": tz_name,
            },
        ).mappings().all()

    params: list[dict[str, Any]] = []
    for record in rows:
        mapped = analytics_record_to_params(dict(record))
        if mapped is not None:
            params.append(mapped)
    return params


def merge_order_params(
    *sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Une listas de órdenes resumidas sin duplicar ``(client_id, order_id)``."""
    merged: dict[tuple[int, int], dict[str, Any]] = {}
    for source in sources:
        for row in source:
            key = (int(row["client_id"]), int(row["order_id"]))
            merged.setdefault(key, row)
    return list(merged.values())


def load_orders_list_order_keys(
    client_ids: list[int],
    *,
    eng: Engine | None = None,
) -> set[tuple[int, int]]:
    """``(client_id, order_id)`` distintos en ``staging.mintsoft_order_line``."""
    if not client_ids:
        return set()

    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT DISTINCT client_id, order_id
                FROM staging.mintsoft_order_line
                WHERE client_id = ANY(:client_ids)
                """
            ),
            {"client_ids": client_ids},
        ).fetchall()

    return {(int(r[0]), int(r[1])) for r in rows}


def filter_orders_not_in_orders_list(
    params_list: list[dict[str, Any]],
    existing_order_keys: set[tuple[int, int]],
) -> list[dict[str, Any]]:
    """Conserva solo órdenes cuyo ``(client_id, order_id)`` no está en ``staging.mintsoft_order_line``."""
    if not existing_order_keys:
        return params_list

    filtered: list[dict[str, Any]] = []
    for row in params_list:
        key = (int(row["client_id"]), int(row["order_id"]))
        if key not in existing_order_keys:
            filtered.append(row)
    return filtered


def insert_orders_new_rows(
    params_list: list[dict[str, Any]],
    *,
    eng: Engine | None = None,
    chunk_size: int | None = None,
    max_retries: int | None = None,
) -> int:
    """Reemplaza el snapshot: vaciar tabla + INSERT de ``params_list``."""
    db = eng or engine
    size = chunk_size if chunk_size is not None else _INSERT_CHUNK_SIZE
    retries = max_retries if max_retries is not None else _INSERT_MAX_RETRIES
    clear_mode = "TRUNCATE" if _use_truncate_for_clear() else "DELETE"

    _log(f"  Vaciando analytics.overview_order_line ({clear_mode})…")
    _clear_snapshot_with_retries(db)

    if not params_list:
        _log("  Sin filas nuevas para insertar")
        return 0

    params_list = enrich_orders_new_records(params_list)

    total = len(params_list)
    n_chunks = (total + size - 1) // size
    inserted = 0
    _log(
        f"  Insertando {total:,} fila(s) "
        f"({n_chunks} chunk(s) de {size})"
    )

    for chunk_idx, start in enumerate(range(0, total, size), start=1):
        chunk = params_list[start : start + size]

        for attempt in range(1, retries + 1):
            try:
                with db.begin() as conn:
                    _prepare_insert_connection(conn)
                    conn.execute(_INSERT_SQL, chunk)
                break
            except OperationalError as exc:
                if attempt >= retries:
                    raise PartialOrdersNewInsertError(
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
                f"  Inserted {inserted:,}/{total:,} rows "
                f"({chunk_idx}/{n_chunks} chunks)"
            )

    return inserted


def summarize_by_client_shortname(params: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in params:
        name = str(row.get("clientshortname") or "UNKNOWN")
        counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def run_sync(*, triggered_by: str = "manual") -> int:
    batch_id = uuid4()
    timings: dict[str, float] = {}
    error_rows = 0
    begin_etl_sync(
        PIPELINE_MINTSOFT_ORDERS_NEW,
        triggered_by=triggered_by,
        batch_id=batch_id,
    )
    try:
        t0 = time.perf_counter()

        t_phase = time.perf_counter()
        _log("Comprobando esquema analytics.overview_order_line + staging.mintsoft_order_line…")
        require_warehouse_relations(engine, MINTSOFT_ORDERS_NEW)
        require_warehouse_relations(engine, MINTSOFT_ORDERS)
        timings["schema"] = time.perf_counter() - t_phase

        client_ids = get_operational_overview_client_ids()
        if not client_ids:
            _log("No hay clientes configurados para Operational Overview.")
            finish_etl_sync(
                PIPELINE_MINTSOFT_ORDERS_NEW,
                status="success",
                rows_upserted=0,
                triggered_by=triggered_by,
                batch_id=batch_id,
            )
            return 0

        run_date = operational_overview_run_date()
        business_tz = str(operational_overview_timezone())

        api_date_params = orders_operational_overview_date_params()
        pages_override = os.environ.get("ETL_ORDERS_MAX_PAGES", "").strip()

        if pages_override:
            _log(
                f"\nOperational Overview Orders ({ORDERS_LIST_ENDPOINT}) — "
                f"ETL_ORDERS_MAX_PAGES={pages_override} para todos"
            )
        else:
            _log(
                f"\nOperational Overview Orders ({ORDERS_LIST_ENDPOINT}) — "
                f"paginas por cliente (default {DEFAULT_MAX_PAGES_PER_CLIENT}), "
                f"IncludeOrderItems=True"
            )
            _log(f"Plan paginas: {format_client_pages_plan(client_ids)}")
        _log(describe_operational_overview_date_range(api_date_params))
        _log(f"Clientes Operational Overview: {client_ids}\n")

        t_api = time.perf_counter()
        _log("Extrayendo órdenes de la API…\n")
        raw_orders = fetch_orders_for_client_ids(
            client_ids,
            max_pages_per_client=int(pages_override) if pages_override else None,
            use_date_filter=False,
            annotate_page=True,
            params=api_date_params,
        )
        timings["api"] = time.perf_counter() - t_api

        t_transform = time.perf_counter()
        frames = build_orders_dataframes_from_order_list(raw_orders)
        detail_rows = frames["orders_detail"].to_dict(orient="records")
        df_namevalues = frames["order_namevalues"]
        namevalue_lookup = build_namevalue_lookup(df_namevalues)
        namevalue_last_updated = build_namevalue_last_updated_lookup(df_namevalues)
        client_shortname_lookup = load_mintsoft_client_shortname_lookup(engine)
        _log(f"Catálogo short_name (mintsoft_client): {len(client_shortname_lookup)} clientes")
        _log(f"Órdenes con namevalues: {len(namevalue_lookup):,}")
        params = build_insert_params(
            detail_rows,
            namevalue_lookup=namevalue_lookup,
            namevalue_last_updated=namevalue_last_updated,
            client_shortname_lookup=client_shortname_lookup,
        )
        timings["transform"] = time.perf_counter() - t_transform

        t_aggregate = time.perf_counter()
        params_summary = aggregate_orders_summary(params)
        timings["aggregate"] = time.perf_counter() - t_aggregate

        t_filter = time.perf_counter()
        list_order_keys = load_orders_list_order_keys(client_ids, eng=engine)
        _log(f"Órdenes en staging.mintsoft_order_line (clientes ETL): {len(list_order_keys):,}")
        api_to_insert = filter_orders_not_in_orders_list(params_summary, list_order_keys)
        api_skipped = len(params_summary) - len(api_to_insert)
        timings["filter"] = time.perf_counter() - t_filter

        t_analytics = time.perf_counter()
        _log(
            f"\nCargando analytics con DESPATCHDATE = {run_date.isoformat()} "
            f"({business_tz})…"
        )
        analytics_lines = load_analytics_params_for_despatch_date(
            client_ids,
            run_date,
            business_tz=business_tz,
            eng=engine,
        )
        analytics_summary = aggregate_orders_summary(analytics_lines)
        api_order_keys = {
            (int(row["client_id"]), int(row["order_id"])) for row in api_to_insert
        }
        analytics_to_insert = [
            row
            for row in analytics_summary
            if (int(row["client_id"]), int(row["order_id"])) not in api_order_keys
        ]
        analytics_skipped_api_dup = len(analytics_summary) - len(analytics_to_insert)
        params_to_insert = merge_order_params(api_to_insert, analytics_to_insert)
        timings["analytics"] = time.perf_counter() - t_analytics

        client_summary = summarize_by_client_shortname(params_to_insert)

        _log(f"Órdenes API (cabeceras): {len(raw_orders):,}")
        _log(f"Filas detalle API: {len(detail_rows):,}")
        _log(f"Filas mapeadas (líneas API): {len(params):,}")
        _log(f"Órdenes resumidas API: {len(params_summary):,}")
        _log(f"API omitidas (en staging.mintsoft_order_line): {api_skipped:,}")
        _log(f"Órdenes API a insertar: {len(api_to_insert):,}")
        _log(f"Filas analytics (despacho hoy): {len(analytics_lines):,}")
        _log(f"Órdenes resumidas analytics: {len(analytics_summary):,}")
        _log(f"Analytics omitidas (duplicado API): {analytics_skipped_api_dup:,}")
        _log(f"Órdenes analytics a insertar: {len(analytics_to_insert):,}")
        _log(f"Total órdenes a insertar: {len(params_to_insert):,}")
        if client_summary:
            _log("Filas por CLIENTSHORTNAME:")
            for short_name, count in client_summary.items():
                _log(f"  {short_name}: {count:,}")

        _log("\nGuardando snapshot en analytics.overview_order_line…\n")
        t_db = time.perf_counter()
        try:
            rows_inserted = insert_orders_new_rows(params_to_insert, eng=engine)
        except PartialOrdersNewInsertError as partial_exc:
            error_rows = partial_exc.rows_committed
            raise

        timings["db"] = time.perf_counter() - t_db
        timings["total"] = time.perf_counter() - t0
        finish_etl_sync(
            PIPELINE_MINTSOFT_ORDERS_NEW,
            status="success",
            rows_upserted=rows_inserted,
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        from services.operational_overview_snapshot import capture_operational_overview_snapshot

        capture_operational_overview_snapshot(eng=engine)
        _log(
            f"\nOK analytics.overview_order_line: {rows_inserted:,} órdenes resumidas"
        )
        print_timing_breakdown(
            "sync_mintsoft_orders_new",
            timings,
            _ORDERS_NEW_TIMING_PHASES,
        )
        return rows_inserted
    except Exception as exc:
        finish_etl_sync(
            PIPELINE_MINTSOFT_ORDERS_NEW,
            status="error",
            rows_upserted=error_rows,
            error_message=str(exc),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


if __name__ == "__main__":
    triggered_by = os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual"
    run_sync(triggered_by=triggered_by)
