"""
Refresco de ``mintsoft_analysis_container``:

- Fuente ASN: ``mintsoft_asn_list`` con ``asn_status_name <> 'BOOKEDIN'``.
- Join por ``(client_id, item_productid)`` con ``mintsoft_products_cartons``.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.container_pallet_validation import apply_pallet_calculations_to_records

_INSERT_CHUNK_SIZE = 500

_ASN_NOT_BOOKEDIN_WHERE = """
    UPPER(TRIM(COALESCE(a.asn_status_name, ''))) <> 'BOOKEDIN'
"""

_SELECT_JOIN_SQL = text(
    f"""
    SELECT
        a.client_id,
        a.asn_id,
        a.asn_item_id,
        a.item_productid,
        a.client_short_name,
        a.po_reference,
        a.asn_status_name,
        a.item_sku,
        a.item_name,
        a.item_quantityexpected,
        a.item_quantitybooked,
        a.item_quantityreceieved,
        a.estimated_delivery,
        a.booked_in_date,
        c.carton_id,
        c.carton_quantity,
        c.carton_height,
        c.carton_width,
        c.carton_depth,
        c.carton_weight,
        c.carton_barcode,
        c.carton_last_updated,
        c.pallet_sizes,
        a.row_payload AS asn_payload,
        c.carton_payload,
        c.product_payload
    FROM mintsoft_asn_list AS a
    LEFT JOIN mintsoft_products_cartons AS c
        ON c.client_id = a.client_id
       AND c.mintsoft_product_id = a.item_productid
    WHERE {_ASN_NOT_BOOKEDIN_WHERE}
    ORDER BY a.client_id, a.asn_id, a.asn_item_id
    """
)

_UPSERT_SQL = text(
    """
    INSERT INTO mintsoft_analysis_container (
        client_id, asn_id, asn_item_id,
        item_productid, client_short_name, po_reference, asn_status_name,
        item_sku, item_name,
        item_quantityexpected, item_quantitybooked, item_quantityreceieved,
        estimated_delivery, booked_in_date,
        carton_id, carton_quantity,
        carton_height, carton_width, carton_depth, carton_weight,
        carton_barcode, carton_last_updated,
        pallet_sizes,
        units_per_pallet,
        calc_quantity_units, calc_total_cartons,
        calc_mono_pallets, calc_cartons_per_mono_pallet,
        calc_remainder_units, calc_remainder_cartons,
        asn_mono_pallets_total, asn_multi_pallets,
        analysis_row, refreshed_at
    )
    VALUES (
        :client_id, :asn_id, :asn_item_id,
        :item_productid, :client_short_name, :po_reference, :asn_status_name,
        :item_sku, :item_name,
        :item_quantityexpected, :item_quantitybooked, :item_quantityreceieved,
        :estimated_delivery, :booked_in_date,
        :carton_id, :carton_quantity,
        :carton_height, :carton_width, :carton_depth, :carton_weight,
        :carton_barcode, :carton_last_updated,
        CAST(:pallet_sizes AS jsonb),
        :units_per_pallet,
        :calc_quantity_units, :calc_total_cartons,
        :calc_mono_pallets, :calc_cartons_per_mono_pallet,
        :calc_remainder_units, :calc_remainder_cartons,
        :asn_mono_pallets_total, :asn_multi_pallets,
        CAST(:analysis_row AS jsonb), :refreshed_at
    )
    ON CONFLICT (client_id, asn_id, asn_item_id)
    DO UPDATE SET
        item_productid = EXCLUDED.item_productid,
        client_short_name = EXCLUDED.client_short_name,
        po_reference = EXCLUDED.po_reference,
        asn_status_name = EXCLUDED.asn_status_name,
        item_sku = EXCLUDED.item_sku,
        item_name = EXCLUDED.item_name,
        item_quantityexpected = EXCLUDED.item_quantityexpected,
        item_quantitybooked = EXCLUDED.item_quantitybooked,
        item_quantityreceieved = EXCLUDED.item_quantityreceieved,
        estimated_delivery = EXCLUDED.estimated_delivery,
        booked_in_date = EXCLUDED.booked_in_date,
        carton_id = EXCLUDED.carton_id,
        carton_quantity = EXCLUDED.carton_quantity,
        carton_height = EXCLUDED.carton_height,
        carton_width = EXCLUDED.carton_width,
        carton_depth = EXCLUDED.carton_depth,
        carton_weight = EXCLUDED.carton_weight,
        carton_barcode = EXCLUDED.carton_barcode,
        carton_last_updated = EXCLUDED.carton_last_updated,
        pallet_sizes = EXCLUDED.pallet_sizes,
        units_per_pallet = EXCLUDED.units_per_pallet,
        calc_quantity_units = EXCLUDED.calc_quantity_units,
        calc_total_cartons = EXCLUDED.calc_total_cartons,
        calc_mono_pallets = EXCLUDED.calc_mono_pallets,
        calc_cartons_per_mono_pallet = EXCLUDED.calc_cartons_per_mono_pallet,
        calc_remainder_units = EXCLUDED.calc_remainder_units,
        calc_remainder_cartons = EXCLUDED.calc_remainder_cartons,
        asn_mono_pallets_total = EXCLUDED.asn_mono_pallets_total,
        asn_multi_pallets = EXCLUDED.asn_multi_pallets,
        analysis_row = EXCLUDED.analysis_row,
        refreshed_at = EXCLUDED.refreshed_at
    """
)

_DELETE_ORPHANS_SQL = text(
    """
    DELETE FROM mintsoft_analysis_container AS t
    WHERE NOT EXISTS (
        SELECT 1
        FROM mintsoft_asn_list AS a
        WHERE a.client_id = t.client_id
          AND a.asn_id = t.asn_id
          AND a.asn_item_id = t.asn_item_id
          AND UPPER(TRIM(COALESCE(a.asn_status_name, ''))) <> 'BOOKEDIN'
    )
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
    except (TypeError, ValueError):
        pass
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if isinstance(val, pd.Timestamp):
        return None if pd.isna(val) else val.to_pydatetime().replace(microsecond=0)
    return val


def _parse_ts(val: Any) -> Any:
    val = _sql_scalar(val)
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.replace(microsecond=0)
    ts = pd.to_datetime(val, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().replace(microsecond=0)


def _coerce_int_sql(val: Any) -> int | None:
    val = _sql_scalar(val)
    if val is None:
        return None
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _coerce_numeric_sql(val: Any) -> float | None:
    val = _sql_scalar(val)
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _sanitize_upsert_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Convierte NaT/NaN de pandas a NULL para PostgreSQL."""
    out = dict(rec)
    for key in (
        "client_id",
        "asn_id",
        "asn_item_id",
        "item_productid",
        "carton_id",
        "calc_total_cartons",
        "calc_mono_pallets",
        "calc_remainder_cartons",
        "asn_mono_pallets_total",
        "asn_multi_pallets",
    ):
        if key in out:
            out[key] = _coerce_int_sql(out[key])
    for key in (
        "item_quantityexpected",
        "item_quantitybooked",
        "item_quantityreceieved",
        "carton_quantity",
        "carton_height",
        "carton_width",
        "carton_depth",
        "carton_weight",
        "units_per_pallet",
        "calc_quantity_units",
        "calc_cartons_per_mono_pallet",
        "calc_remainder_units",
    ):
        if key in out:
            out[key] = _coerce_numeric_sql(out[key])
    for key in ("estimated_delivery", "booked_in_date", "carton_last_updated", "refreshed_at"):
        if key in out:
            out[key] = _parse_ts(out[key])
    for key in ("pallet_sizes", "analysis_row"):
        if key in out and (out[key] == "" or (isinstance(out[key], str) and not out[key].strip())):
            out[key] = None
    return out


def _json_text(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, str):
        text = val.strip()
        if not text:
            return None
        return val
    return json.dumps(val, ensure_ascii=False, default=str)


def _row_to_params(row: Any, *, refreshed_at: datetime) -> dict[str, Any]:
    mapping = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)

    analysis = {
        "CLIENT_ID": mapping.get("client_id"),
        "ASN_ID": mapping.get("asn_id"),
        "ASN_ITEM_ID": mapping.get("asn_item_id"),
        "ITEM_PRODUCTID": mapping.get("item_productid"),
        "CLIENT_SHORT_NAME": mapping.get("client_short_name"),
        "PO_REFERENCE": mapping.get("po_reference"),
        "ASN_STATUS_NAME": mapping.get("asn_status_name"),
        "ITEM_SKU": mapping.get("item_sku"),
        "ITEM_NAME": mapping.get("item_name"),
        "ITEM_QUANTITYEXPECTED": mapping.get("item_quantityexpected"),
        "ITEM_QUANTITYBOOKED": mapping.get("item_quantitybooked"),
        "ITEM_QUANTITYRECEIEVED": mapping.get("item_quantityreceieved"),
        "ESTIMATED_DELIVERY": mapping.get("estimated_delivery"),
        "BOOKED_IN_DATE": mapping.get("booked_in_date"),
        "CARTON_ID": mapping.get("carton_id"),
        "CARTON_QUANTITY": mapping.get("carton_quantity"),
        "CARTON_HEIGHT": mapping.get("carton_height"),
        "CARTON_WIDTH": mapping.get("carton_width"),
        "CARTON_DEPTH": mapping.get("carton_depth"),
        "CARTON_WEIGHT": mapping.get("carton_weight"),
        "CARTON_BARCODE": mapping.get("carton_barcode"),
        "CARTON_LAST_UPDATED": mapping.get("carton_last_updated"),
        "PALLET_SIZES": mapping.get("pallet_sizes"),
        "ASN_PAYLOAD": mapping.get("asn_payload"),
        "CARTON_PAYLOAD": mapping.get("carton_payload"),
        "PRODUCT_PAYLOAD": mapping.get("product_payload"),
    }

    return {
        "client_id": _coerce_int_sql(mapping.get("client_id")),
        "asn_id": _coerce_int_sql(mapping.get("asn_id")),
        "asn_item_id": _coerce_int_sql(mapping.get("asn_item_id")),
        "item_productid": _coerce_int_sql(mapping.get("item_productid")),
        "client_short_name": _sql_scalar(mapping.get("client_short_name")),
        "po_reference": _sql_scalar(mapping.get("po_reference")),
        "asn_status_name": _sql_scalar(mapping.get("asn_status_name")),
        "item_sku": _sql_scalar(mapping.get("item_sku")),
        "item_name": _sql_scalar(mapping.get("item_name")),
        "item_quantityexpected": _coerce_numeric_sql(mapping.get("item_quantityexpected")),
        "item_quantitybooked": _coerce_numeric_sql(mapping.get("item_quantitybooked")),
        "item_quantityreceieved": _coerce_numeric_sql(mapping.get("item_quantityreceieved")),
        "estimated_delivery": _parse_ts(mapping.get("estimated_delivery")),
        "booked_in_date": _parse_ts(mapping.get("booked_in_date")),
        "carton_id": _coerce_int_sql(mapping.get("carton_id")),
        "carton_quantity": _coerce_numeric_sql(mapping.get("carton_quantity")),
        "carton_height": _coerce_numeric_sql(mapping.get("carton_height")),
        "carton_width": _coerce_numeric_sql(mapping.get("carton_width")),
        "carton_depth": _coerce_numeric_sql(mapping.get("carton_depth")),
        "carton_weight": _coerce_numeric_sql(mapping.get("carton_weight")),
        "carton_barcode": _sql_scalar(mapping.get("carton_barcode")),
        "carton_last_updated": _parse_ts(mapping.get("carton_last_updated")),
        "pallet_sizes": _json_text(mapping.get("pallet_sizes")),
        "analysis_row": _json_text(analysis),
        "refreshed_at": refreshed_at,
    }


def refresh_mintsoft_analysis_container(
    engine: Engine,
    *,
    verbose: bool = True,
) -> int:
    """Reconstruye ``mintsoft_analysis_container`` desde ASN + cartones."""
    from services.etl.schema_bootstrap import ensure_mintsoft_products_schema

    ensure_mintsoft_products_schema(engine)
    run_marker = datetime.now(timezone.utc)
    total_upserted = 0

    with engine.connect() as conn:
        rows = conn.execute(_SELECT_JOIN_SQL).fetchall()

    if verbose:
        _log(f"  Filas ASN (no BOOKEDIN) para análisis: {len(rows)}")

    records = [_row_to_params(row, refreshed_at=run_marker) for row in rows]
    records = apply_pallet_calculations_to_records(records)

    for rec in records:
        analysis_raw = rec.get("analysis_row")
        if isinstance(analysis_raw, str):
            try:
                analysis_obj = json.loads(analysis_raw)
            except json.JSONDecodeError:
                analysis_obj = {}
        elif isinstance(analysis_raw, dict):
            analysis_obj = dict(analysis_raw)
        else:
            analysis_obj = {}
        analysis_obj.update(
            {
                "UNITS_PER_PALLET": rec.get("units_per_pallet"),
                "CALC_QUANTITY_UNITS": rec.get("calc_quantity_units"),
                "CALC_TOTAL_CARTONS": rec.get("calc_total_cartons"),
                "CALC_MONO_PALLETS": rec.get("calc_mono_pallets"),
                "CALC_CARTONS_PER_MONO_PALLET": rec.get("calc_cartons_per_mono_pallet"),
                "CALC_REMAINDER_UNITS": rec.get("calc_remainder_units"),
                "CALC_REMAINDER_CARTONS": rec.get("calc_remainder_cartons"),
                "ASN_MONO_PALLETS_TOTAL": rec.get("asn_mono_pallets_total"),
                "ASN_MULTI_PALLETS": rec.get("asn_multi_pallets"),
            }
        )
        rec["analysis_row"] = _json_text(analysis_obj)

    for start in range(0, len(records), _INSERT_CHUNK_SIZE):
        chunk = [_sanitize_upsert_record(rec) for rec in records[start : start + _INSERT_CHUNK_SIZE]]
        if not chunk:
            continue
        with engine.begin() as conn:
            conn.execute(_UPSERT_SQL, chunk)
        total_upserted += len(chunk)

    with engine.begin() as conn:
        conn.execute(text("SET lock_timeout = '120s'"))
        deleted = conn.execute(_DELETE_ORPHANS_SQL).rowcount

    if verbose:
        _log(
            f"  mintsoft_analysis_container listo: {total_upserted} filas upsert; "
            f"huérfanas eliminadas: {deleted or 0}"
        )
    return total_upserted


_LOAD_ANALYSIS_SQL = text(
    """
    SELECT
        client_id,
        asn_id,
        asn_item_id,
        item_productid,
        client_short_name,
        po_reference,
        asn_status_name,
        item_sku,
        item_name,
        item_quantityexpected,
        item_quantitybooked,
        item_quantityreceieved,
        estimated_delivery,
        booked_in_date,
        carton_id,
        carton_quantity,
        carton_height,
        carton_width,
        carton_depth,
        carton_weight,
        carton_barcode,
        carton_last_updated,
        pallet_sizes,
        units_per_pallet,
        calc_quantity_units,
        calc_total_cartons,
        calc_mono_pallets,
        calc_cartons_per_mono_pallet,
        calc_remainder_units,
        calc_remainder_cartons,
        asn_mono_pallets_total,
        asn_multi_pallets,
        refreshed_at
    FROM mintsoft_analysis_container
    ORDER BY estimated_delivery DESC NULLS LAST, client_short_name, asn_id
    """
)


def get_container_refresh_token(engine: Engine | None = None) -> str:
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        refreshed_at, row_count = conn.execute(
            text(
                """
                SELECT
                    COALESCE(MAX(refreshed_at)::text, '0'),
                    COUNT(*)::bigint
                FROM mintsoft_analysis_container
                """
            )
        ).one()
    return f"{refreshed_at}|{row_count}"


def get_container_client_options(engine: Engine | None = None) -> list[str]:
    from services.database import engine as default_engine

    db = engine or default_engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT DISTINCT client_short_name
                FROM mintsoft_analysis_container
                WHERE client_short_name IS NOT NULL
                  AND TRIM(client_short_name) <> ''
                ORDER BY client_short_name
                """
            )
        ).fetchall()
    names = [str(r[0]).strip() for r in rows if r[0]]
    return ["All"] + names


def load_container_analysis_dataframe(engine: Engine | None = None):
    import pandas as pd

    from services.database import engine as default_engine
    from services.etl.schema_bootstrap import ensure_mintsoft_products_schema

    db = engine or default_engine
    ensure_mintsoft_products_schema(db)
    with db.connect() as conn:
        return pd.read_sql(_LOAD_ANALYSIS_SQL, conn)


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    from services.database import engine
    from services.etl.schema_bootstrap import ensure_mintsoft_products_schema

    _log("Asegurando tablas container…")
    ensure_mintsoft_products_schema(engine)
    _log("Refrescando mintsoft_analysis_container…")
    n = refresh_mintsoft_analysis_container(engine, verbose=True)
    _log(f"OK — {n} filas")
