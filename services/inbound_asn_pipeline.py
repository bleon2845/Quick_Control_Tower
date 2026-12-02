"""
Pipeline ASN Inbound (misma lógica que la rama API legacy; consumido por `api/app/services/kpi/inbound_service.py`).

Transforma ``asn_detail`` antes de filtros de sidebar (mes/cliente/período).
"""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services import columns as col

COLUMNS_DELETE_API = [
    "PRODUCTSUPPLIERID",
    "ASNSTATUS_COLOUR",
    "ASNSTATUS_TEXTCOLOUR",
    "ASNSTATUS_ID",
    "ASNSTATUS_LASTUPDATEDBYUSER",
    "ASNSTATUSID",
    "WAREHOUSEID",
    "CLIENTID",
    "_REQUESTED_CLIENT_ID",
    "ITEM_ASNID",
    "ITEM_PRODUCTID",
    "ITEM_SSCCNUMBER",
    "ITEM_EAN",
    "ITEM_UPC",
    "ITEM_HASSERIALNUMBER",
    "ITEM_HASEXPIRYDATE",
    "ITEM_HASBATCHNUMBER",
    "ITEM_ID",
    "ITEM_LASTUPDATEDBYUSER",
    "ITEM_LASTUPDATED",
    "ASNSTATUS_LASTUPDATED",
]

COLUMNS_RENAME_API = {
    "ITEM_QUANTITYEXPECTED": "QUANTITYEXPECTED",
    "ITEM_QUANTITYRECEIEVED": "QUANTITYRECEIEVED",
    "ITEM_SKU": "SKU",
    "ITEM_QUANTITYBOOKED": "QUANTITYBOOKED",
    "ITEM_ONORDER": "QUANTITYEXPECTEDLEFT",
}

DATETIME_COLUMNS_API = [
    "ESTIMATEDDELIVERY",
    "ESTIMATEDTIMETODOCK",
    "WAREHOUSEBOOKEDDATE",
    "BOOKEDINDATE",
    "LASTUPDATED",
]

ON_TIME_THRESHOLDS_BY_TYPE = {
    "NORMAL": 2,
    "RETURN": 7,
}

HISTORICAL_DATE_COLUMN = "BOOKEDINDATE"


def transform_asn_detail_for_analytics(df_asn_detail: pd.DataFrame) -> pd.DataFrame:
    """Aplica delete/rename/fechas/KPIs calculados (sin filtros de sidebar)."""
    if df_asn_detail is None or df_asn_detail.empty:
        return pd.DataFrame()

    df = df_asn_detail.copy()
    df = col.delete_columns(df, COLUMNS_DELETE_API)
    df = col.rename_columns(df, COLUMNS_RENAME_API)
    df = col.convert_api_datetime_columns_to_mdy(df, DATETIME_COLUMNS_API)
    df = col.add_business_days_diff_column(
        df,
        new_column_name="DAYS_PROCESS",
        end_date_column="BOOKEDINDATE",
        start_date_column="ESTIMATEDTIMETODOCK",
        fallback_start_date_column="ESTIMATEDDELIVERY",
    )
    df = col.add_type_from_poreference_column(
        df,
        source_column="POREFERENCE",
        target_column="TYPE",
    )
    df = col.add_on_time_status_column(
        df,
        source_days_column="DAYS_PROCESS",
        target_column="ON_TIME",
        threshold_days=2,
        type_column="TYPE",
        thresholds_by_type=ON_TIME_THRESHOLDS_BY_TYPE,
    )
    if "QUANTITYEXPECTED" in df.columns and "QUANTITYBOOKED" in df.columns:
        df = col.add_received_pct_column(
            df,
            expected_column="QUANTITYEXPECTED",
            received_column="QUANTITYBOOKED",
            target_column="RECEIVED_PCT",
            decimals=1,
            default_value=0,
        )
    return df


def align_inbound_asn_column_order(
    df: pd.DataFrame,
    column_order: list[str] | None,
) -> pd.DataFrame:
    """Misma orden de columnas que el DataFrame transformado vía API."""
    if df.empty or not column_order:
        return df
    ordered = [c for c in column_order if c in df.columns]
    extra = [c for c in df.columns if c not in ordered]
    return df[ordered + extra]


def parse_inbound_datetime_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Parsea fechas sin desplazamiento UTC (datos ya transformados en analytics_row)."""
    if df.empty:
        return df
    out = df.copy()
    for col_name in DATETIME_COLUMNS_API:
        if col_name in out.columns:
            out[col_name] = pd.to_datetime(out[col_name], errors="coerce")
    return out


def prepare_analytics_dataframe_for_inbound(
    df: pd.DataFrame,
    *,
    column_order: list[str] | None = None,
    normalize_dates: bool = True,
) -> pd.DataFrame:
    """
    Normalización para inbound. Con ``normalize_dates=False`` solo parsea fechas
    (PostgreSQL / analytics_row ya pasó por transform + -6h).
    """
    if df.empty:
        return df
    if normalize_dates:
        df = col.convert_api_datetime_columns_to_mdy(df, DATETIME_COLUMNS_API)
    else:
        df = parse_inbound_datetime_columns(df)
    return align_inbound_asn_column_order(df, column_order)


def load_asn_detail_from_mintsoft_list(eng: Engine | None = None) -> pd.DataFrame:
    """``asn_detail`` crudo (payload normalizado) desde ``staging.mintsoft_asn_line``."""
    from services.database import engine as default_engine

    db = eng or default_engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT client_id, asn_id, asn_item_id, row_payload
                FROM staging.mintsoft_asn_line
                ORDER BY client_id, asn_id, asn_item_id
                """
            )
        ).fetchall()

    if not rows:
        return pd.DataFrame()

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

    df = pd.DataFrame(payloads)
    df.columns = [str(c).strip().replace(".", "_").upper() for c in df.columns]
    return df
