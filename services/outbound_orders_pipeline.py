"""
Pipeline Orders Outbound (misma lógica que ``pages/Outbound_Client_KPIs.py``, rama API).

Transforma ``orders_detail`` + ``order_namevalues`` antes de filtros de sidebar.
"""

from __future__ import annotations

import pandas as pd

from services import columns as col
from services.constants.outbound_constants import (
    COLUMNS_DELETE_API,
    DATETIME_COLUMNS_API,
    DEFAULT_ONTIME_RULE,
    HISTORICAL_DATE_COLUMN,
    ID_SHORTNAME_DICT,
    LANDERS_CHANNEL_REMAP,
    NAME_ORDER_STATUS,
    NAMEVALUE_TARGET_NAMES,
    ONTIME_RULES_BY_CLIENT,
    US_HOLIDAYS,
)


def normalize_landers_channel_names(df: pd.DataFrame) -> pd.DataFrame:
    """LANDERS: Channel API / Manual input → Distribuidores USA."""
    if df.empty or "CHANNEL_NAME" not in df.columns:
        return df
    out = df.copy()
    client_series = (
        out["CLIENTSHORTNAME"].astype("string").fillna("").str.upper().str.strip()
        if "CLIENTSHORTNAME" in out.columns
        else pd.Series("", index=out.index)
    )
    channel_series = out["CHANNEL_NAME"].astype("string").fillna("").str.upper().str.strip()
    landers_mask = client_series == "LANDERS"
    for source_name, target_name in LANDERS_CHANNEL_REMAP.items():
        remap_mask = landers_mask & (channel_series == source_name.upper())
        out.loc[remap_mask, "CHANNEL_NAME"] = target_name
    return out


def apply_outbound_ontime_rules(df: pd.DataFrame) -> pd.DataFrame:
    """ONTIME solo para DESPATCHED; reglas por cliente + default 2 días hábiles."""
    if df.empty:
        return df
    out = df.copy()
    out = col.add_ontime_by_client_rules(
        out,
        client_column="CLIENTSHORTNAME",
        target_column="ONTIME",
        rules=ONTIME_RULES_BY_CLIENT,
        default_rule=DEFAULT_ONTIME_RULE,
    )
    if "ORDER_STATUS_NAME" in out.columns:
        despatched_mask = (
            out["ORDER_STATUS_NAME"]
            .astype("string")
            .str.upper()
            .str.strip()
            == "DESPATCHED"
        )
        out.loc[~despatched_mask, "ONTIME"] = None
    return out


def transform_orders_detail_for_analytics(
    df_orders_detail: pd.DataFrame,
    df_order_namevalues: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Aplica delete/rename/fechas/KPIs calculados (sin filtros de sidebar)."""
    if df_orders_detail is None or df_orders_detail.empty:
        return pd.DataFrame()

    df = df_orders_detail.copy()
    df = col.delete_columns(df, COLUMNS_DELETE_API)

    if df_order_namevalues is not None and not df_order_namevalues.empty:
        df_status_orders = df_order_namevalues.copy()
        if "ORDER_NUMBER" in df_status_orders.columns and "ORDERNUMBER" not in df_status_orders.columns:
            df_status_orders = col.rename_columns(
                df_status_orders,
                {"ORDER_NUMBER": "ORDERNUMBER"},
            )
        df = col.add_order_namevalue_columns(
            df,
            df_status_orders,
            target_names=NAMEVALUE_TARGET_NAMES,
            order_column="ORDERNUMBER",
            name_column="NAME",
            value_column="VALUE",
        )

    df = col.map_column_from_dict(
        df,
        source_column="ORDERSTATUSID",
        target_column="ORDER_STATUS_NAME",
        mapping=NAME_ORDER_STATUS,
        default_value="UNKNOWN",
    )

    df = col.add_clientshortname_from_clientid(
        df,
        clientid_column="CLIENTID",
        target_column="CLIENTSHORTNAME",
        mapping=ID_SHORTNAME_DICT,
    )

    if "CHANNEL_NAME" not in df.columns and "CHANNEL" in df.columns:
        df = col.rename_columns(df, {"CHANNEL": "CHANNEL_NAME"})

    df = normalize_landers_channel_names(df)

    df = col.convert_api_datetime_columns_to_mdy(df, DATETIME_COLUMNS_API)

    if "ORDERDATE" in df.columns:
        df["START_REFERENCE_DATE"] = pd.to_datetime(df["ORDERDATE"], errors="coerce")
    else:
        df["START_REFERENCE_DATE"] = pd.NaT

    df = col.add_business_duration_days_hours_columns(
        df,
        start_column="START_REFERENCE_DATE",
        end_column="DESPATCHDATE",
        holidays=US_HOLIDAYS,
        days_column="PROCESSCOMPLETE_DAYS",
        hours_column="PROCESSCOMPLETE_HOURS",
    )

    picking_finish = (
        pd.to_datetime(df["PICKINGFINISHTIME"], errors="coerce")
        if "PICKINGFINISHTIME" in df.columns
        else pd.Series(pd.NaT, index=df.index)
    )
    despatch_reference = (
        pd.to_datetime(df["DESPATCHDATE"], errors="coerce")
        if "DESPATCHDATE" in df.columns
        else pd.Series(pd.NaT, index=df.index)
    )
    missing_picking_finish_mask = picking_finish.isna() & despatch_reference.notna()
    df["PICKINGFINISHTIME_EFFECTIVE"] = picking_finish.combine_first(despatch_reference)

    df = col.add_business_duration_days_hours_columns(
        df,
        start_column="START_REFERENCE_DATE",
        end_column="PICKINGSTARTTIME",
        holidays=US_HOLIDAYS,
        days_column="TIMESTARTPICKING_DAYS",
        hours_column="TIMESTARTPICKING_HOURS",
    )
    df = col.add_business_duration_days_hours_columns(
        df,
        start_column="PICKINGSTARTTIME",
        end_column="PICKINGFINISHTIME_EFFECTIVE",
        holidays=US_HOLIDAYS,
        days_column="TOTALTIMEPICKING_DAYS",
        hours_column="TOTALTIMEPICKING_HOURS",
    )
    df = col.add_business_duration_days_hours_columns(
        df,
        start_column="START_REFERENCE_DATE",
        end_column="PICKINGFINISHTIME_EFFECTIVE",
        holidays=US_HOLIDAYS,
        days_column="TIMECREATIONUNTILPACKED_DAYS",
        hours_column="TIMECREATIONUNTILPACKED_HOURS",
    )
    df = col.add_business_duration_days_hours_columns(
        df,
        start_column="PICKINGFINISHTIME_EFFECTIVE",
        end_column="DESPATCHDATE",
        holidays=US_HOLIDAYS,
        days_column="TIMESTAGE_DAYS",
        hours_column="TIMESTAGE_HOURS",
    )

    order_datetime = (
        pd.to_datetime(df["ORDERDATE"], errors="coerce")
        if "ORDERDATE" in df.columns
        else pd.Series(pd.NaT, index=df.index)
    )
    required_despatch_datetime = (
        pd.to_datetime(df["REQUIREDDESPATCHDATE"], errors="coerce")
        if "REQUIREDDESPATCHDATE" in df.columns
        else pd.Series(pd.NaT, index=df.index)
    )
    df["CUTOFFTIMECOMPLIANCE"] = None
    valid_order_datetime = order_datetime.notna()
    valid_datetimes = valid_order_datetime & required_despatch_datetime.notna()
    order_minutes = (
        order_datetime.dt.hour * 60
        + order_datetime.dt.minute
        + (order_datetime.dt.second / 60)
    )
    is_between_11_and_18 = (order_minutes >= (11 * 60)) & (order_minutes <= (18 * 60))
    same_order_required_date = (
        order_datetime.dt.normalize() == required_despatch_datetime.dt.normalize()
    )
    late_mask = valid_datetimes & is_between_11_and_18 & same_order_required_date
    on_time_mask = valid_order_datetime & ~late_mask
    df.loc[late_mask, "CUTOFFTIMECOMPLIANCE"] = "Late"
    df.loc[on_time_mask, "CUTOFFTIMECOMPLIANCE"] = "On Time"

    df = apply_outbound_ontime_rules(df)

    df = col.add_observation_missing_datetime_columns(
        df,
        required_columns=[
            "START_REFERENCE_DATE",
            "DESPATCHDATE",
            "PICKINGSTARTTIME",
            "PICKINGFINISHTIME_EFFECTIVE",
        ],
        target_column="OBSERVATION",
    )

    if missing_picking_finish_mask.any():
        fallback_note = "PICKINGFINISHTIME missing; DESPATCHDATE used as fallback"
        existing_obs = df["OBSERVATION"].astype("string").fillna("").str.strip()
        df.loc[missing_picking_finish_mask, "OBSERVATION"] = existing_obs[
            missing_picking_finish_mask
        ].apply(
            lambda text: fallback_note if text == "" else f"{text}; {fallback_note}"
        )

    df = col.apply_firstname_companyname_validations(
        df,
        firstname_column="FIRSTNAME",
        companyname_column="COMPANYNAME",
    )
    return df


def parse_outbound_datetime_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Parsea fechas sin desplazamiento UTC (datos ya transformados en analytics_row)."""
    if df.empty:
        return df
    out = df.copy()
    extra = ["PICKINGFINISHTIME_EFFECTIVE", "START_REFERENCE_DATE"]
    for col_name in DATETIME_COLUMNS_API + extra:
        if col_name in out.columns:
            out[col_name] = pd.to_datetime(out[col_name], errors="coerce")
    return out


def prepare_analytics_dataframe_for_outbound(
    df: pd.DataFrame,
    *,
    normalize_dates: bool = True,
) -> pd.DataFrame:
    """Normalización para Outbound KPIs desde PostgreSQL."""
    if df.empty:
        return df
    if normalize_dates:
        df = col.convert_api_datetime_columns_to_mdy(df, DATETIME_COLUMNS_API)
    else:
        df = parse_outbound_datetime_columns(df)
    df = normalize_landers_channel_names(df)
    df = apply_outbound_ontime_rules(df)
    return df
