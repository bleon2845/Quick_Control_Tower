"""
Refresco de ``analytics.order_line`` desde ``staging.mintsoft_order_line`` + namevalues.

Solo **inserta** filas nuevas (``ON CONFLICT DO NOTHING``). Antes de transformar en pandas,
excluye en SQL las filas cuya PK ya existe en ``analytics.order_line``.

Modos (``ETL_ORDERS_ANALYTICS_REFRESH_MODE``):

- ``despatched_recent`` (default): candidatas desde list con ``order_status_name = DESPATCHED``
  y ``despatch_date >=`` hoy UTC 00:00 menos N días (``ETL_ORDERS_ANALYTICS_DESPATCH_DAYS_BACK``, default 5).
- ``open``: pedidos no terminales (excluye DESPATCHED / CANCELLED).
- ``all``: todo el historial en ``staging.mintsoft_order_line``.
"""

from __future__ import annotations

import math
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.constants.order_constants import (
    TERMINAL_ORDER_STATUS_IDS,
    TERMINAL_ORDER_STATUS_NAMES,
)
from services.etl.json_safe import dumps_jsonb, sanitize_for_jsonb
from services.outbound_orders_pipeline import (
    prepare_analytics_dataframe_for_outbound,
    transform_orders_detail_for_analytics,
)

_READ_BATCH_SIZE = 10_000
_INSERT_CHUNK_SIZE = 1000
_DEFAULT_DESPATCH_DAYS_BACK = 5
RefreshMode = Literal["despatched_recent", "open", "all"]

# Excluye DESPATCHED / CANCELLED por nombre en payload, columna SQL o ORDERSTATUSID.
_LIST_ROW_NOT_TERMINAL_WHERE = """
    NOT (
        UPPER(TRIM(COALESCE(row_payload->>'ORDER_STATUS_NAME', '')))
            IN ('DESPATCHED', 'CANCELLED')
        OR UPPER(TRIM(COALESCE(order_status_name, '')))
            IN ('DESPATCHED', 'CANCELLED')
        OR order_status_id IN (3, 4)
        OR (
            CASE
                WHEN row_payload ? 'ORDERSTATUSID'
                     AND jsonb_typeof(row_payload->'ORDERSTATUSID') = 'number'
                    THEN (row_payload->>'ORDERSTATUSID')::int
                WHEN NULLIF(TRIM(row_payload->>'ORDERSTATUSID'), '') ~ '^[0-9]+(\\.[0-9]+)?$'
                    THEN TRIM(row_payload->>'ORDERSTATUSID')::numeric::int
                ELSE NULL
            END
        ) IN (3, 4)
    )
"""

_LIST_ROW_DESPATCHED_WHERE = """
    (
        UPPER(TRIM(COALESCE(order_status_name, ''))) = 'DESPATCHED'
        OR order_status_id = 4
        OR UPPER(TRIM(COALESCE(row_payload->>'ORDER_STATUS_NAME', ''))) = 'DESPATCHED'
        OR (
            CASE
                WHEN row_payload ? 'ORDERSTATUSID'
                     AND jsonb_typeof(row_payload->'ORDERSTATUSID') = 'number'
                    THEN (row_payload->>'ORDERSTATUSID')::int
                WHEN NULLIF(TRIM(row_payload->>'ORDERSTATUSID'), '') ~ '^[0-9]+(\\.[0-9]+)?$'
                    THEN TRIM(row_payload->>'ORDERSTATUSID')::numeric::int
                ELSE NULL
            END
        ) = 4
    )
    AND despatch_date IS NOT NULL
    AND despatch_date >= :despatch_since
"""

# Omite filas cuya PK ya está en analytics (evita transform pandas innecesario).
_LIST_ROW_NOT_IN_ANALYTICS_WHERE = """
    NOT EXISTS (
        SELECT 1
        FROM analytics.order_line AS a
        WHERE a.client_id = staging.mintsoft_order_line.client_id
          AND a.order_id = staging.mintsoft_order_line.order_id
          AND a.order_item_id = staging.mintsoft_order_line.order_item_id
    )
"""

# Excluye filas sin nombre de cliente utilizable en list (columna o payload JSON).
_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE = """
    NULLIF(TRIM(COALESCE(
        client_short_name,
        row_payload->>'CLIENTSHORTNAME',
        row_payload->>'ClientShortName',
        ''
    )), '') IS NOT NULL
"""

_COUNT_REFRESHABLE_SQL = text(
    f"""
    SELECT count(*)
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_NOT_TERMINAL_WHERE}
      AND {_LIST_ROW_NOT_IN_ANALYTICS_WHERE}
      AND {_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE}
    """
)

_SELECT_REFRESHABLE_BATCH_SQL = text(
    f"""
    SELECT client_id, order_id, order_item_id, row_payload
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_NOT_TERMINAL_WHERE}
      AND {_LIST_ROW_NOT_IN_ANALYTICS_WHERE}
      AND {_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE}
    ORDER BY client_id, order_id, order_item_id
    LIMIT :lim OFFSET :off
    """
)

_COUNT_DESPATCHED_RECENT_SQL = text(
    f"""
    SELECT count(*)
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_DESPATCHED_WHERE}
      AND {_LIST_ROW_NOT_IN_ANALYTICS_WHERE}
      AND {_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE}
    """
)

_COUNT_DESPATCHED_RECENT_IN_LIST_SQL = text(
    f"""
    SELECT count(*)
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_DESPATCHED_WHERE}
    """
)

_SELECT_DESPATCHED_RECENT_BATCH_SQL = text(
    f"""
    SELECT client_id, order_id, order_item_id, row_payload
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_DESPATCHED_WHERE}
      AND {_LIST_ROW_NOT_IN_ANALYTICS_WHERE}
      AND {_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE}
    ORDER BY client_id, order_id, order_item_id
    LIMIT :lim OFFSET :off
    """
)

_COUNT_ALL_NOT_IN_ANALYTICS_SQL = text(
    f"""
    SELECT count(*)
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_NOT_IN_ANALYTICS_WHERE}
      AND {_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE}
    """
)

_SELECT_ALL_NOT_IN_ANALYTICS_BATCH_SQL = text(
    f"""
    SELECT client_id, order_id, order_item_id, row_payload
    FROM staging.mintsoft_order_line
    WHERE {_LIST_ROW_NOT_IN_ANALYTICS_WHERE}
      AND {_LIST_ROW_HAS_CLIENT_SHORTNAME_WHERE}
    ORDER BY client_id, order_id, order_item_id
    LIMIT :lim OFFSET :off
    """
)


def _despatch_days_back() -> int:
    raw = os.environ.get(
        "ETL_ORDERS_ANALYTICS_DESPATCH_DAYS_BACK",
        str(_DEFAULT_DESPATCH_DAYS_BACK),
    ).strip()
    try:
        return max(0, int(raw))
    except ValueError:
        return _DEFAULT_DESPATCH_DAYS_BACK


def despatch_window_start_utc(
    *,
    run_at: datetime | None = None,
    days_back: int | None = None,
) -> datetime:
    """
    Inicio de ventana ``despatch_date`` en UTC: hoy 00:00 menos ``days_back`` días.

    Ej.: corrida 2026-07-02 con ``days_back=5`` → ``2026-06-27 00:00:00+00``.
    """
    now = run_at or datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    back = _despatch_days_back() if days_back is None else max(0, days_back)
    return today_start - timedelta(days=back)


def _resolve_refresh_mode(
    *,
    refresh_mode: str | None = None,
    refresh_all: bool | None = None,
) -> RefreshMode:
    if refresh_all is True:
        return "all"
    if refresh_all is False:
        return "open"
    raw = (refresh_mode or os.environ.get("ETL_ORDERS_ANALYTICS_REFRESH_MODE", "")).strip().lower()
    if not raw:
        legacy = os.environ.get("ETL_ORDERS_ANALYTICS_REFRESH_ALL", "").strip().lower()
        if legacy in ("1", "true", "yes", "y"):
            return "all"
        if legacy in ("0", "false", "no", "n"):
            return "open"
        return "despatched_recent"
    if raw in ("despatched_recent", "despatched", "recent_despatched"):
        return "despatched_recent"
    if raw in ("open", "non_terminal", "incremental"):
        return "open"
    if raw in ("all", "full", "true", "1"):
        return "all"
    return "despatched_recent"


def _analytics_refresh_includes_terminal(refresh_all: bool | None = None) -> bool:
    """Compatibilidad legacy — preferir ``_resolve_refresh_mode``."""
    return _resolve_refresh_mode(refresh_all=refresh_all) == "all"


def _log(msg: str) -> None:
    print(msg, flush=True)


def _sql_scalar(val: Any) -> Any:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    if isinstance(val, float) and math.isnan(val):
        return None
    if isinstance(val, pd.Timestamp):
        return None if pd.isna(val) else val.to_pydatetime().replace(microsecond=0)
    return val


def _parse_ts(val: Any) -> Any:
    val = _sql_scalar(val)
    if val is None:
        return None
    if isinstance(val, pd.Timestamp):
        return None if pd.isna(val) else val.to_pydatetime().replace(microsecond=0)
    ts = pd.to_datetime(val, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().replace(microsecond=0)


def _payloads_from_rows(rows: list[Any]) -> pd.DataFrame:
    payloads: list[dict[str, Any]] = []
    for client_id, order_id, order_item_id, payload in rows:
        row = payload if isinstance(payload, dict) else dict(payload)
        row = dict(row)
        row.setdefault("REQUESTED_CLIENT_ID", client_id)
        row.setdefault("ID", order_id)
        row.setdefault("ITEM_ID", order_item_id if order_item_id else None)
        row["_PK_CLIENT_ID"] = client_id
        row["_PK_ORDER_ID"] = order_id
        row["_PK_ORDER_ITEM_ID"] = order_item_id
        payloads.append(row)

    if not payloads:
        return pd.DataFrame()

    df = pd.DataFrame(payloads)
    df.columns = [str(c).strip().replace(".", "_").upper() for c in df.columns]
    return df


def _load_namevalues_lookup(engine: Engine) -> dict[tuple[int, int], pd.DataFrame]:
    """Mapa (client_id, order_id) → DataFrame de namevalues."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT client_id, order_id, namevalues_payload
                FROM staging.mintsoft_order_namevalue
                """
            )
        ).fetchall()

    lookup: dict[tuple[int, int], pd.DataFrame] = {}
    all_nv: list[dict[str, Any]] = []
    for client_id, order_id, payload in rows:
        arr = payload if isinstance(payload, list) else []
        for nv in arr:
            if not isinstance(nv, dict):
                continue
            rec = {str(k).upper(): v for k, v in nv.items()}
            rec.setdefault("REQUESTED_CLIENT_ID", client_id)
            rec.setdefault("ORDER_ID", order_id)
            all_nv.append(rec)

    if not all_nv:
        return lookup

    df_all = pd.DataFrame(all_nv)
    df_all.columns = [str(c).strip().replace(".", "_").upper() for c in df_all.columns]

    if "REQUESTED_CLIENT_ID" not in df_all.columns or "ORDER_ID" not in df_all.columns:
        return lookup

    for (cid, oid), group in df_all.groupby(["REQUESTED_CLIENT_ID", "ORDER_ID"], dropna=False):
        if cid is None or oid is None:
            continue
        try:
            key = (int(cid), int(oid))
        except (TypeError, ValueError):
            continue
        lookup[key] = group.reset_index(drop=True)

    return lookup


def _namevalues_for_batch(
    df_detail: pd.DataFrame,
    lookup: dict[tuple[int, int], pd.DataFrame],
) -> pd.DataFrame:
    if df_detail.empty or not lookup:
        return pd.DataFrame()

    keys: set[tuple[int, int]] = set()
    cid_col = df_detail.get("_PK_CLIENT_ID", df_detail.get("REQUESTED_CLIENT_ID"))
    oid_col = df_detail.get("_PK_ORDER_ID", df_detail.get("ID"))
    if cid_col is None or oid_col is None:
        return pd.DataFrame()

    for cid, oid in zip(cid_col, oid_col, strict=False):
        if cid is None or oid is None:
            continue
        try:
            keys.add((int(cid), int(oid)))
        except (TypeError, ValueError):
            continue

    frames = [lookup[k] for k in keys if k in lookup]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def _row_to_db_record(
    client_id: int,
    order_id: int,
    order_item_id: int,
    row: dict[str, Any],
    *,
    refreshed_at: object,
) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "order_id": order_id,
        "order_item_id": order_item_id,
        "client_shortname": _sql_scalar(row.get("CLIENTSHORTNAME")),
        "order_number": _sql_scalar(row.get("ORDERNUMBER")),
        "order_status_name": _sql_scalar(row.get("ORDER_STATUS_NAME")),
        "order_date": _parse_ts(row.get("ORDERDATE")),
        "despatch_date": _parse_ts(row.get("DESPATCHDATE")),
        "required_despatch_date": _parse_ts(row.get("REQUIREDDESPATCHDATE")),
        "picking_finish_time": _parse_ts(
            row.get("PICKINGFINISHTIME_EFFECTIVE") or row.get("PICKINGFINISHTIME")
        ),
        "channel_name": _sql_scalar(row.get("CHANNEL_NAME") or row.get("CHANNEL")),
        "item_sku": _sql_scalar(row.get("ITEM_SKU")),
        "item_quantity": _sql_scalar(row.get("ITEM_QUANTITY")),
        "ontime": _sql_scalar(row.get("ONTIME")),
        "cutoff_time_compliance": _sql_scalar(row.get("CUTOFFTIMECOMPLIANCE")),
        "processcomplete_days": _sql_scalar(row.get("PROCESSCOMPLETE_DAYS")),
        "timestartpicking_days": _sql_scalar(row.get("TIMESTARTPICKING_DAYS")),
        "totaltimepicking_days": _sql_scalar(row.get("TOTALTIMEPICKING_DAYS")),
        "timestage_days": _sql_scalar(row.get("TIMESTAGE_DAYS")),
        "analytics_row": dumps_jsonb(row),
        "refreshed_at": refreshed_at,
    }


def _dataframe_to_analytics_records(
    df: pd.DataFrame,
    *,
    refreshed_at: object,
) -> list[dict[str, Any]]:
    if df.empty:
        return []

    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        cid = row.get("_PK_CLIENT_ID") or row.get("REQUESTED_CLIENT_ID")
        oid = row.get("_PK_ORDER_ID") or row.get("ID")
        item_id = row.get("_PK_ORDER_ITEM_ID")
        if cid is None or oid is None:
            continue
        if item_id is None or (isinstance(item_id, float) and pd.isna(item_id)):
            item_id = 0
        else:
            item_id = int(item_id)

        clean = sanitize_for_jsonb(
            {
                str(k).upper(): v
                for k, v in row.items()
                if not str(k).upper().startswith("_PK_")
            }
        )
        records.append(
            _row_to_db_record(int(cid), int(oid), item_id, clean, refreshed_at=refreshed_at)
        )
    return records


_INSERT_NEW_SQL = text(
    """
    INSERT INTO analytics.order_line (
        client_id, order_id, order_item_id,
        client_shortname, order_number, order_status_name,
        order_date, despatch_date, required_despatch_date, picking_finish_time,
        channel_name, item_sku, item_quantity,
        ontime, cutoff_time_compliance,
        processcomplete_days, timestartpicking_days, totaltimepicking_days, timestage_days,
        analytics_row, refreshed_at
    )
    VALUES (
        :client_id, :order_id, :order_item_id,
        :client_shortname, :order_number, :order_status_name,
        :order_date, :despatch_date, :required_despatch_date, :picking_finish_time,
        :channel_name, :item_sku, :item_quantity,
        :ontime, :cutoff_time_compliance,
        :processcomplete_days, :timestartpicking_days, :totaltimepicking_days, :timestage_days,
        CAST(:analytics_row AS jsonb), :refreshed_at
    )
    ON CONFLICT (client_id, order_id, order_item_id) DO NOTHING
    """
)


def _insert_new_records(engine: Engine, records: list[dict[str, Any]]) -> int:
    """Inserta solo claves que aún no existen en ``analytics.order_line``."""
    if not records:
        return 0

    inserted = 0
    for start in range(0, len(records), _INSERT_CHUNK_SIZE):
        chunk = records[start : start + _INSERT_CHUNK_SIZE]
        with engine.begin() as conn:
            result = conn.execute(_INSERT_NEW_SQL, chunk)
            rowcount = result.rowcount
            if rowcount is not None and rowcount >= 0:
                inserted += rowcount
    return inserted


# Analytics es insert-only: filas históricas no se regeneran. Copia NUMBEROFPARCELS
# desde list.row_payload hacia analytics_row cuando la clave aún no existe.
_BACKFILL_NUMBEROFPARCELS_SQL = text(
    """
    UPDATE analytics.order_line AS a
    SET analytics_row = a.analytics_row || jsonb_build_object(
            'NUMBEROFPARCELS', l.row_payload->'NUMBEROFPARCELS'
        )
    FROM staging.mintsoft_order_line AS l
    WHERE a.client_id = l.client_id
      AND a.order_id = l.order_id
      AND a.order_item_id = l.order_item_id
      AND l.row_payload ? 'NUMBEROFPARCELS'
      AND jsonb_typeof(l.row_payload->'NUMBEROFPARCELS') <> 'null'
      AND NOT COALESCE(a.analytics_row ? 'NUMBEROFPARCELS', false)
    """
)


def backfill_numberofparcels_from_list(engine: Engine) -> int:
    """Rellena ``analytics_row.NUMBEROFPARCELS`` desde ``staging.mintsoft_order_line``."""
    with engine.begin() as conn:
        result = conn.execute(_BACKFILL_NUMBEROFPARCELS_SQL)
        rowcount = result.rowcount
    return rowcount if rowcount is not None and rowcount >= 0 else 0


def refresh_mintsoft_orders_analytics(
    engine: Engine,
    *,
    verbose: bool = True,
    refresh_all: bool | None = None,
    refresh_mode: str | None = None,
) -> int:
    """
    Inserta filas nuevas desde ``staging.mintsoft_order_line`` (sin UPDATE ni DELETE).

    Default (``despatched_recent``): candidatas DESPATCHED con ``despatch_date`` en ventana reciente.
    ``refresh_mode=open``: pedidos no terminales. ``refresh_mode=all``: historial completo en list.

    Antes del insert, copia ``NUMBEROFPARCELS`` a ``analytics_row`` en filas históricas
    que aún no tienen la clave (analytics es insert-only).
    """
    run_marker = datetime.now(timezone.utc)
    mode = _resolve_refresh_mode(refresh_mode=refresh_mode, refresh_all=refresh_all)
    despatch_since = despatch_window_start_utc(run_at=run_marker)
    despatch_params = {"despatch_since": despatch_since}

    with engine.connect() as conn:
        total_list = conn.execute(text("SELECT count(*) FROM staging.mintsoft_order_line")).scalar() or 0
        list_candidates = 0
        if mode == "all":
            list_candidates = total_list
            total_refreshable = (
                conn.execute(_COUNT_ALL_NOT_IN_ANALYTICS_SQL).scalar() or 0
            )
        elif mode == "despatched_recent":
            list_candidates = (
                conn.execute(_COUNT_DESPATCHED_RECENT_IN_LIST_SQL, despatch_params).scalar() or 0
            )
            total_refreshable = (
                conn.execute(_COUNT_DESPATCHED_RECENT_SQL, despatch_params).scalar() or 0
            )
        else:
            list_candidates = conn.execute(
                text(
                    f"""
                    SELECT count(*)
                    FROM staging.mintsoft_order_line
                    WHERE {_LIST_ROW_NOT_TERMINAL_WHERE}
                    """
                )
            ).scalar() or 0
            total_refreshable = conn.execute(_COUNT_REFRESHABLE_SQL).scalar() or 0

    if verbose:
        _log(f"  Filas en staging.mintsoft_order_line: {total_list}")
        if mode == "all":
            _log(
                f"  Modo insert: historial completo — "
                f"{list_candidates} en list; {total_refreshable} nuevas (sin PK en analytics)"
            )
        elif mode == "despatched_recent":
            _log(
                "  Modo insert: DESPATCHED con despatch_date >= "
                f"{despatch_since.isoformat()} "
                f"(ultimos {_despatch_days_back()} dias desde 00:00 UTC) — "
                f"{list_candidates} candidatas en list; "
                f"{total_refreshable} nuevas (sin PK en analytics)"
            )
        else:
            _log(
                f"  Modo insert: solo no terminales "
                f"({', '.join(sorted(TERMINAL_ORDER_STATUS_NAMES))} excluidos) — "
                f"{list_candidates} en list; {total_refreshable} nuevas (sin PK en analytics)"
            )

    if total_list == 0:
        if verbose:
            _log("  staging.mintsoft_order_line vacia - sin candidatas para insertar")
        return 0

    backfilled = backfill_numberofparcels_from_list(engine)
    if verbose:
        _log(f"  Backfill NUMBEROFPARCELS desde list: {backfilled} filas actualizadas")

    if total_refreshable == 0:
        if verbose:
            _log("  Sin filas nuevas que insertar (todas las candidatas ya estan en analytics)")
        return 0

    nv_lookup = _load_namevalues_lookup(engine)
    if verbose:
        _log(f"  Ordenes con namevalues: {len(nv_lookup)}")

    total_candidates = 0
    total_inserted = 0
    offset = 0

    if mode == "all":
        select_sql = _SELECT_ALL_NOT_IN_ANALYTICS_BATCH_SQL
        batch_params: dict[str, Any] = {"lim": _READ_BATCH_SIZE, "off": 0}
    elif mode == "despatched_recent":
        select_sql = _SELECT_DESPATCHED_RECENT_BATCH_SQL
        batch_params = {"lim": _READ_BATCH_SIZE, "off": 0, **despatch_params}
    else:
        select_sql = _SELECT_REFRESHABLE_BATCH_SQL
        batch_params = {"lim": _READ_BATCH_SIZE, "off": 0}

    while offset < total_refreshable:
        batch_params["off"] = offset
        with engine.connect() as conn:
            batch_rows = conn.execute(select_sql, batch_params).fetchall()

        if not batch_rows:
            break

        raw = _payloads_from_rows(batch_rows)
        if mode == "open":
            raw = _filter_non_terminal_dataframe(raw)
        if raw.empty:
            offset += len(batch_rows)
            continue

        df_nv = _namevalues_for_batch(raw, nv_lookup)
        df = transform_orders_detail_for_analytics(raw, df_nv)
        records = _dataframe_to_analytics_records(df, refreshed_at=run_marker)
        if records:
            total_candidates += len(records)
            total_inserted += _insert_new_records(engine, records)

        offset += len(batch_rows)
        if verbose:
            _log(
                f"  Procesadas {offset}/{total_refreshable} nuevas "
                f"-> {total_inserted} insertadas"
            )

    if verbose:
        _log(
            f"  analytics.order_line listo: {total_inserted} filas nuevas insertadas "
            f"({total_candidates} candidatas evaluadas; historial conservado)"
        )
    return total_inserted


def _coerce_status_id(val: object) -> int | None:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _is_terminal_row(row: dict[str, Any]) -> bool:
    name = str(row.get("ORDER_STATUS_NAME") or "").strip().upper()
    if name in TERMINAL_ORDER_STATUS_NAMES:
        return True
    status_id = _coerce_status_id(row.get("ORDERSTATUSID"))
    return status_id in TERMINAL_ORDER_STATUS_IDS


def _filter_non_terminal_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Respaldo en Python por si el filtro SQL no cubre un formato de payload."""
    if df.empty:
        return df
    mask = ~df.apply(lambda r: _is_terminal_row(r.to_dict()), axis=1)
    return df.loc[mask].copy()


_SQL_OVERLAY_TO_DF: tuple[tuple[str, str], ...] = (
    ("client_shortname", "CLIENTSHORTNAME"),
    ("order_number", "ORDERNUMBER"),
    ("order_status_name", "ORDER_STATUS_NAME"),
    ("order_date", "ORDERDATE"),
    ("despatch_date", "DESPATCHDATE"),
    ("required_despatch_date", "REQUIREDDESPATCHDATE"),
    ("picking_finish_time", "PICKINGFINISHTIME_EFFECTIVE"),
    ("channel_name", "CHANNEL_NAME"),
    ("item_sku", "ITEM_SKU"),
    ("item_quantity", "ITEM_QUANTITY"),
    ("ontime", "ONTIME"),
    ("cutoff_time_compliance", "CUTOFFTIMECOMPLIANCE"),
    ("processcomplete_days", "PROCESSCOMPLETE_DAYS"),
    ("timestartpicking_days", "TIMESTARTPICKING_DAYS"),
    ("totaltimepicking_days", "TOTALTIMEPICKING_DAYS"),
    ("timestage_days", "TIMESTAGE_DAYS"),
)

_LOAD_ANALYTICS_SELECT = """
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
        channel_name,
        item_sku,
        item_quantity,
        ontime,
        cutoff_time_compliance,
        processcomplete_days,
        timestartpicking_days,
        totaltimepicking_days,
        timestage_days,
        analytics_row
    FROM analytics.order_line
"""

_MONTH_NAME_TO_NUM = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}

_PERIOD_TO_MONTHS = {
    "Q1": (1, 2, 3),
    "Q2": (4, 5, 6),
    "Q3": (7, 8, 9),
    "Q4": (10, 11, 12),
}


def _year_all_lookback_years() -> int:
    """When UI year=All, bound despatch_date to recent years (0 = no bound)."""
    raw = os.getenv("QCT_KPI_YEAR_ALL_LOOKBACK_YEARS", "2")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 2
    return max(0, value)


def orders_analytics_sql_filters(
    *,
    year: str = "All",
    client: str = "All",
    month: str = "All",
    period: str = "All",
    apply_month_period: bool = False,
) -> tuple[str, dict[str, Any]]:
    """Build WHERE clause + bind params for analytics.order_line.

    Year+client are always applied when set so pandas never loads the full table.
    Month/period stay off by default: monthly charts need every month of the year.
    """
    clauses: list[str] = ["despatch_date IS NOT NULL"]
    params: dict[str, Any] = {}

    year_value: int | None = None
    if year not in ("", "All"):
        try:
            year_value = int(year)
        except (TypeError, ValueError):
            year_value = None

    if year_value is not None:
        clauses.append(
            "despatch_date >= make_date(:filter_year, 1, 1)"
            " AND despatch_date < make_date(:filter_year_next, 1, 1)"
        )
        params["filter_year"] = year_value
        params["filter_year_next"] = year_value + 1
    else:
        lookback = _year_all_lookback_years()
        if lookback > 0:
            from_year = datetime.now(timezone.utc).year - lookback + 1
            clauses.append("despatch_date >= make_date(:despatch_from_year, 1, 1)")
            params["despatch_from_year"] = from_year

    if client not in ("", "All"):
        clauses.append("UPPER(TRIM(client_shortname)) = :filter_client")
        params["filter_client"] = client.strip().upper()

    if apply_month_period:
        month_num = _MONTH_NAME_TO_NUM.get(month)
        if month_num:
            clauses.append("EXTRACT(MONTH FROM despatch_date) = :filter_month")
            params["filter_month"] = month_num
        period_months = _PERIOD_TO_MONTHS.get(period)
        if period_months:
            clauses.append("EXTRACT(MONTH FROM despatch_date) = ANY(:filter_period_months)")
            params["filter_period_months"] = list(period_months)

    return " AND ".join(clauses), params


def _merge_sql_into_analytics_row(record: dict[str, Any]) -> dict[str, Any]:
    raw = record.get("analytics_row")
    row = dict(raw) if isinstance(raw, dict) else dict(raw or {})
    for sql_key, df_key in _SQL_OVERLAY_TO_DF:
        val = record.get(sql_key)
        if val is not None:
            row[df_key] = val
    row["_PK_CLIENT_ID"] = record.get("client_id")
    row["_PK_ORDER_ID"] = record.get("order_id")
    row["_PK_ORDER_ITEM_ID"] = record.get("order_item_id")
    return row


def get_analytics_refresh_token(engine: Engine | None = None) -> str:
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        refreshed_at, row_count = conn.execute(
            text(
                """
                SELECT
                    COALESCE(MAX(refreshed_at)::text, '0'),
                    COUNT(*)::bigint
                FROM analytics.order_line
                """
            )
        ).one()
    return f"{refreshed_at}|{row_count}"


def get_analytics_client_options(engine: Engine | None = None) -> list[str]:
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT DISTINCT client_shortname
                FROM analytics.order_line
                WHERE client_shortname IS NOT NULL
                  AND TRIM(client_shortname) <> ''
                ORDER BY client_shortname
                """
            )
        ).fetchall()
    names = [str(r[0]).strip().upper() for r in rows if r[0]]
    return ["All"] + names


def load_analytics_dataframe(
    engine: Engine | None = None,
    *,
    year: str = "All",
    month: str = "All",
    period: str = "All",
    client: str = "All",
    apply_month_period: bool = False,
) -> pd.DataFrame:
    from services.database import engine as default_engine

    db = engine or default_engine
    where_sql, params = orders_analytics_sql_filters(
        year=year,
        month=month,
        period=period,
        client=client,
        apply_month_period=apply_month_period,
    )
    sql = text(
        _LOAD_ANALYTICS_SELECT
        + f" WHERE {where_sql} ORDER BY client_id, order_id, order_item_id"
    )
    with db.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()

    if not rows:
        return pd.DataFrame()

    payloads = [_merge_sql_into_analytics_row(dict(r)) for r in rows]
    df = pd.DataFrame(payloads)
    df.columns = [str(c).strip().replace(".", "_").upper() for c in df.columns]
    return prepare_analytics_dataframe_for_outbound(df, normalize_dates=False)


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    from services.database import engine
    from services.etl.sync_run_log import (
        PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
        register_etl_sync,
    )
    from services.warehouse_schema_requirements import (
        MINTSOFT_ORDERS_ANALYTICS,
        require_warehouse_relations,
    )

    _log("Comprobando tabla analytics.order_line...")
    require_warehouse_relations(engine, MINTSOFT_ORDERS_ANALYTICS)
    _log("Refrescando analytics.order_line...")
    try:
        n = refresh_mintsoft_orders_analytics(engine, verbose=True)
        register_etl_sync(
            PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
            status="success",
            rows_upserted=n,
            triggered_by="manual",
        )
        _log(f"OK - analytics.order_line: {n} filas")
    except Exception as exc:
        register_etl_sync(
            PIPELINE_MINTSOFT_ORDERS_ANALYTICS,
            status="error",
            error_message=str(exc),
            triggered_by="manual",
        )
        _log(f"ERROR: {type(exc).__name__}: {exc}")
        raise
