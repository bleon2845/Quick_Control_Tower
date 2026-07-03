"""
Refresco incremental de ``mintsoft_asn_analytics`` desde ``mintsoft_asn_list``.

Solo **INSERT** de filas que:
- no existen aún en ``mintsoft_asn_analytics``, y
- tienen ``asn_status_name`` en BOOKEDIN, BOOKEDIN-PARTIAL o PARTIALLYBOOKED.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.constants.asn_constants import (
    ANALYTICS_ALLOWED_ASN_STATUS_LABELS,
    is_allowed_inbound_analytics_status,
)
from services.etl.json_safe import dumps_jsonb, sanitize_for_jsonb
from services.inbound_asn_pipeline import (
    prepare_analytics_dataframe_for_inbound,
    transform_asn_detail_for_analytics,
)

_READ_BATCH_SIZE = 10_000
_INSERT_CHUNK_SIZE = 1000

# Filtro SQL equivalente a ``is_allowed_inbound_analytics_status`` (compact upper).
_STATUS_FILTER_SQL = """
    regexp_replace(upper(trim(coalesce(s.asn_status_name, ''))), '[\\s_-]+', '', 'g')
    IN ('BOOKEDIN', 'BOOKEDINPARTIAL', 'PARTIALLYBOOKED')
"""

_COUNT_PENDING_SQL = text(
    f"""
    SELECT count(*)
    FROM mintsoft_asn_list AS s
    WHERE NOT EXISTS (
        SELECT 1
        FROM mintsoft_asn_analytics AS a
        WHERE a.client_id = s.client_id
          AND a.asn_id = s.asn_id
          AND a.asn_item_id = s.asn_item_id
    )
    AND {_STATUS_FILTER_SQL}
    """
)

_LOAD_PENDING_BATCH_SQL = text(
    f"""
    SELECT s.client_id, s.asn_id, s.asn_item_id, s.row_payload
    FROM mintsoft_asn_list AS s
    WHERE NOT EXISTS (
        SELECT 1
        FROM mintsoft_asn_analytics AS a
        WHERE a.client_id = s.client_id
          AND a.asn_id = s.asn_id
          AND a.asn_item_id = s.asn_item_id
    )
    AND {_STATUS_FILTER_SQL}
    ORDER BY s.client_id, s.asn_id, s.asn_item_id
    LIMIT :lim OFFSET :off
    """
)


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
    for client_id, asn_id, asn_item_id, payload in rows:
        row = payload if isinstance(payload, dict) else dict(payload)
        row = dict(row)
        row.setdefault("REQUESTED_CLIENT_ID", client_id)
        row.setdefault("ID", asn_id)
        row.setdefault("ITEM_ID", asn_item_id if asn_item_id else None)
        row["_PK_CLIENT_ID"] = client_id
        row["_PK_ASN_ID"] = asn_id
        row["_PK_ASN_ITEM_ID"] = asn_item_id
        payloads.append(row)

    if not payloads:
        return pd.DataFrame()

    df = pd.DataFrame(payloads)
    df.columns = [str(c).strip().replace(".", "_").upper() for c in df.columns]
    return df


def _row_to_db_record(
    client_id: int,
    asn_id: int,
    asn_item_id: int,
    row: dict[str, Any],
    *,
    refreshed_at: object,
) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "asn_id": asn_id,
        "asn_item_id": asn_item_id,
        "client_shortname": _sql_scalar(row.get("CLIENTSHORTNAME")),
        "po_reference": _sql_scalar(row.get("POREFERENCE")),
        "asn_status": _sql_scalar(row.get("ASNSTATUS_NAME") or row.get("ASNSTATUS")),
        "booked_in_date": _parse_ts(row.get("BOOKEDINDATE")),
        "estimated_delivery": _parse_ts(row.get("ESTIMATEDDELIVERY")),
        "estimated_time_to_dock": _parse_ts(row.get("ESTIMATEDTIMETODOCK")),
        "type": _sql_scalar(row.get("TYPE")),
        "on_time": _sql_scalar(row.get("ON_TIME")),
        "days_process": _sql_scalar(row.get("DAYS_PROCESS")),
        "sku": _sql_scalar(row.get("SKU")),
        "quantity_expected": _sql_scalar(row.get("QUANTITYEXPECTED")),
        "quantity_booked": _sql_scalar(row.get("QUANTITYBOOKED")),
        "quantity_received": _sql_scalar(row.get("QUANTITYRECEIEVED")),
        "received_pct": _sql_scalar(row.get("RECEIVED_PCT")),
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
        aid = row.get("_PK_ASN_ID") or row.get("ID")
        item_id = row.get("_PK_ASN_ITEM_ID")
        if cid is None or aid is None:
            continue
        if item_id is None or (isinstance(item_id, float) and pd.isna(item_id)):
            item_id = 0
        else:
            item_id = int(item_id)

        status_raw = row.get("ASNSTATUS_NAME") or row.get("ASNSTATUS")
        if not is_allowed_inbound_analytics_status(status_raw):
            continue

        clean = sanitize_for_jsonb(
            {
                str(k).upper(): v
                for k, v in row.items()
                if not str(k).upper().startswith("_PK_")
            }
        )
        records.append(
            _row_to_db_record(int(cid), int(aid), item_id, clean, refreshed_at=refreshed_at)
        )
    return records


_INSERT_SQL = text(
    """
    INSERT INTO mintsoft_asn_analytics (
        client_id, asn_id, asn_item_id,
        client_shortname, po_reference, asn_status,
        booked_in_date, estimated_delivery, estimated_time_to_dock,
        type, on_time, days_process, sku,
        quantity_expected, quantity_booked, quantity_received, received_pct,
        analytics_row, refreshed_at
    )
    VALUES (
        :client_id, :asn_id, :asn_item_id,
        :client_shortname, :po_reference, :asn_status,
        :booked_in_date, :estimated_delivery, :estimated_time_to_dock,
        :type, :on_time, :days_process, :sku,
        :quantity_expected, :quantity_booked, :quantity_received, :received_pct,
        CAST(:analytics_row AS jsonb), :refreshed_at
    )
    ON CONFLICT (client_id, asn_id, asn_item_id) DO NOTHING
    """
)

_DELETE_ORPHANS_SQL = text(
    """
    DELETE FROM mintsoft_asn_analytics AS a
    WHERE NOT EXISTS (
        SELECT 1
        FROM mintsoft_asn_list AS s
        WHERE s.client_id = a.client_id
          AND s.asn_id = a.asn_id
          AND s.asn_item_id = a.asn_item_id
    )
    """
)


def _insert_records(engine: Engine, records: list[dict[str, Any]]) -> int:
    if not records:
        return 0
    inserted = 0
    for start in range(0, len(records), _INSERT_CHUNK_SIZE):
        chunk = records[start : start + _INSERT_CHUNK_SIZE]
        with engine.begin() as conn:
            result = conn.execute(_INSERT_SQL, chunk)
            inserted += int(result.rowcount or 0)
    return inserted


def refresh_mintsoft_asn_analytics(engine: Engine, *, verbose: bool = True) -> int:
    """Inserta solo filas nuevas en analytics (estados Booked In permitidos)."""
    from datetime import datetime, timezone

    run_marker = datetime.now(timezone.utc)
    allowed_label = ", ".join(ANALYTICS_ALLOWED_ASN_STATUS_LABELS)

    with engine.connect() as conn:
        total_list = conn.execute(text("SELECT count(*) FROM mintsoft_asn_list")).scalar() or 0
        total_analytics = conn.execute(text("SELECT count(*) FROM mintsoft_asn_analytics")).scalar() or 0
        pending = conn.execute(_COUNT_PENDING_SQL).scalar() or 0

    if verbose:
        _log(f"  Filas en mintsoft_asn_list: {total_list}")
        _log(f"  Filas en mintsoft_asn_analytics: {total_analytics}")
        _log(f"  Pendientes insert (nuevas + estado permitido): {pending}")
        _log(f"  Estados permitidos: {allowed_label}")

    if pending == 0:
        with engine.begin() as conn:
            conn.execute(text("SET lock_timeout = '120s'"))
            deleted = conn.execute(_DELETE_ORPHANS_SQL).rowcount
        if verbose:
            _log(f"  Sin filas nuevas — huérfanas eliminadas: {deleted or 0}")
        return 0

    total_inserted = 0
    offset = 0

    while offset < pending:
        with engine.connect() as conn:
            batch_rows = conn.execute(
                _LOAD_PENDING_BATCH_SQL,
                {"lim": _READ_BATCH_SIZE, "off": offset},
            ).fetchall()

        if not batch_rows:
            break

        raw = _payloads_from_rows(batch_rows)
        df = transform_asn_detail_for_analytics(raw)
        records = _dataframe_to_analytics_records(df, refreshed_at=run_marker)
        if records:
            total_inserted += _insert_records(engine, records)

        offset += len(batch_rows)
        if verbose:
            _log(
                f"  Leídas {offset}/{pending} candidatas -> "
                f"{total_inserted} insertadas en analytics"
            )

    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '120s'"))
        deleted = conn.execute(_DELETE_ORPHANS_SQL).rowcount

    if verbose:
        _log(
            f"  mintsoft_asn_analytics listo: {total_inserted} filas insertadas; "
            f"huérfanas eliminadas: {deleted or 0}"
        )
    return total_inserted


# Columnas SQL denormalizadas: fuente de verdad si el JSON no trae el campo.
_SQL_OVERLAY_TO_DF: tuple[tuple[str, str], ...] = (
    ("client_shortname", "CLIENTSHORTNAME"),
    ("po_reference", "POREFERENCE"),
    ("asn_status", "ASNSTATUS_NAME"),
    ("booked_in_date", "BOOKEDINDATE"),
    ("estimated_delivery", "ESTIMATEDDELIVERY"),
    ("estimated_time_to_dock", "ESTIMATEDTIMETODOCK"),
    ("type", "TYPE"),
    ("on_time", "ON_TIME"),
    ("days_process", "DAYS_PROCESS"),
    ("sku", "SKU"),
    ("quantity_expected", "QUANTITYEXPECTED"),
    ("quantity_booked", "QUANTITYBOOKED"),
    ("quantity_received", "QUANTITYRECEIEVED"),
    ("received_pct", "RECEIVED_PCT"),
)

_LOAD_ANALYTICS_SQL = text(
    """
    SELECT
        client_id,
        asn_id,
        asn_item_id,
        client_shortname,
        po_reference,
        asn_status,
        booked_in_date,
        estimated_delivery,
        estimated_time_to_dock,
        type,
        on_time,
        days_process,
        sku,
        quantity_expected,
        quantity_booked,
        quantity_received,
        received_pct,
        analytics_row
    FROM mintsoft_asn_analytics
    ORDER BY client_id, asn_id, asn_item_id
    """
)


def _merge_sql_into_analytics_row(record: dict[str, Any]) -> dict[str, Any]:
    """Combina ``analytics_row`` con columnas SQL (p. ej. ``po_reference``)."""
    raw = record.get("analytics_row")
    row = dict(raw) if isinstance(raw, dict) else dict(raw or {})
    for sql_key, df_key in _SQL_OVERLAY_TO_DF:
        val = record.get(sql_key)
        if val is not None:
            row[df_key] = val
    if record.get("asn_status") is not None:
        row.setdefault("ASNSTATUS", record["asn_status"])
    row["_PK_CLIENT_ID"] = record.get("client_id")
    row["_PK_ASN_ID"] = record.get("asn_id")
    row["_PK_ASN_ITEM_ID"] = record.get("asn_item_id")
    return row


def get_analytics_refresh_token(engine: Engine | None = None) -> str:
    """Token para invalidar caché Streamlit tras un sync/refresh ETL."""
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        refreshed_at, row_count = conn.execute(
            text(
                """
                SELECT
                    COALESCE(MAX(refreshed_at)::text, '0'),
                    COUNT(*)::bigint
                FROM mintsoft_asn_analytics
                """
            )
        ).one()
    return f"{refreshed_at}|{row_count}"


def get_analytics_client_options(engine: Engine | None = None) -> list[str]:
    """Clientes distintos en analytics (para filtros sidebar)."""
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT DISTINCT client_shortname
                FROM mintsoft_asn_analytics
                WHERE client_shortname IS NOT NULL
                  AND TRIM(client_shortname) <> ''
                ORDER BY client_shortname
                """
            )
        ).fetchall()
    names = [str(r[0]).strip().upper() for r in rows if r[0]]
    return ["All"] + names


def load_analytics_dataframe(engine: Engine | None = None) -> pd.DataFrame:
    """DataFrame listo para filtros/gráficos (mismas columnas que post-transform API)."""
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        rows = conn.execute(_LOAD_ANALYTICS_SQL).mappings().all()

    if not rows:
        return pd.DataFrame()

    payloads = [_merge_sql_into_analytics_row(dict(r)) for r in rows]
    df = pd.DataFrame(payloads)
    df.columns = [str(c).strip().replace(".", "_").upper() for c in df.columns]
    return prepare_analytics_dataframe_for_inbound(df, normalize_dates=False)


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    from services.database import engine
    from services.etl.schema_bootstrap import ensure_mintsoft_asn_analytics_only

    _log("Asegurando tabla mintsoft_asn_analytics (si falta)...")
    ensure_mintsoft_asn_analytics_only(engine)
    _log("Refrescando mintsoft_asn_analytics...")
    try:
        n = refresh_mintsoft_asn_analytics(engine, verbose=True)
        _log(f"OK - mintsoft_asn_analytics: {n} filas")
    except Exception as exc:
        _log(f"ERROR: {type(exc).__name__}: {exc}")
        raise
