"""Inbound KPI dashboard — wraps existing ``services/`` analytics."""

from __future__ import annotations

from typing import Any

import pandas as pd

from api.app.services.kpi.cache_keys import filters_hash
from api.app.services.kpi.common import (
    KpiFilterParams,
    enforce_client_for_user,
    resolve_client_options,
    with_kpi_last_sync,
)
from api.app.services.kpi.data_cache import get_cached_analytics
from api.app.services.kpi.response_cache import with_response_cache
from services import asn_analysis
from services import columns as col
from services import filters
from services.app_auth_store import AppUser
from services.etl.mintsoft_asn_analytics_transform import (
    get_analytics_client_options,
    get_analytics_refresh_token,
    load_analytics_dataframe,
)
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ASN, get_pipeline_last_sync
from services.inbound_asn_pipeline import HISTORICAL_DATE_COLUMN
from services.inbound_summary_deltas import build_inbound_summary_deltas
from services.kpi_chart_data import inbound_historical_chart_data
from services.kpi_help_text import inbound_ontime_help, on_time_gross_net_help
from qct.modules.warehouse.api import quantity_received_status, with_compliance_statuses
from services.kpi_json import dataframe_to_records, summary_dict
from services.kpi_on_time import (
    apply_on_time_net,
    attach_justifications,
    justification_report_headers,
    load_customer_responsible_orders,
    on_time_refresh_token,
)

DISPLAY_DATE_COLUMNS = [
    "ESTIMATEDDELIVERY",
    "ESTIMATEDTIMETODOCK",
    "WAREHOUSEBOOKEDDATE",
    "BOOKEDINDATE",
    "LASTUPDATED",
]

EMPTY_SUMMARY = {
    "total_orders": 0,
    "on_time_orders": 0,
    "late_orders": 0,
    "on_time_pct": 0,
    "late_pct": 0,
    "on_time_net_orders": 0,
    "on_time_net_pct": 0,
    "late_net_orders": 0,
    "late_net_pct": 0,
    "on_time_customer_excused": 0,
    "quantity_expected": 0,
    "quantity_received": 0,
    "quantity_received_pct": 0,
    "quantity_pending": 0,
    "total_lines": 0,
}

_TAB_TYPE_FILTER: dict[str, str | None] = {
    "total": None,
    "normal": "NORMAL",
    "return": "RETURN",
}

LATE_TABLE_PAGE_SIZE = 100


def _with_inbound_statuses(summary: dict[str, Any]) -> dict[str, Any]:
    payload = with_compliance_statuses(summary)
    payload["quantityReceivedStatus"] = quantity_received_status(payload.get("quantity_received_pct"))
    return payload


def _load_raw_df() -> pd.DataFrame:
    return get_cached_analytics(
        "inbound",
        loader=load_analytics_dataframe,
        refresh_token_fn=get_analytics_refresh_token,
    )


def _apply_filters(df: pd.DataFrame, params: KpiFilterParams, *, for_historical: bool) -> pd.DataFrame:
    if df.empty:
        return df
    return filters.apply_analysis_filters(
        df,
        month_filter="All" if for_historical else params.month,
        client_filter=params.client,
        period_filter="All",
        date_column=HISTORICAL_DATE_COLUMN,
        client_column="CLIENTSHORTNAME",
        year_filter=params.year,
        date_dayfirst=False,
    )


def _resolve_tab(tab: str) -> tuple[str, str | None]:
    tab_key = tab if tab in _TAB_TYPE_FILTER else "total"
    return tab_key, _TAB_TYPE_FILTER[tab_key]


def _filter_tab_df(df: pd.DataFrame, type_filter: str | None) -> pd.DataFrame:
    if not type_filter or "TYPE" not in df.columns:
        return df
    view = df.copy()
    view["TYPE"] = view["TYPE"].astype("string").str.upper().str.strip()
    return view[view["TYPE"] == type_filter.upper()]


def _load_frames(
    user: AppUser,
    params: KpiFilterParams,
) -> tuple[tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame] | None, dict[str, Any] | None]:
    params.client = enforce_client_for_user(params.client, user)
    params.data_source = "postgresql"

    try:
        df_raw = _load_raw_df()
    except Exception as exc:
        return None, {"error": str(exc), "empty": True}

    if df_raw.empty:
        return None, {
            "empty": True,
            "message": "mintsoft_asn_analytics is empty. Run: python -m services.etl.sync_mintsoft_asn",
            "meta": build_inbound_meta(user),
        }

    df_historical = _apply_filters(df_raw, params, for_historical=True)
    df_filtered = _apply_filters(df_raw, params, for_historical=False)
    df_detail_view = col.format_datetime_columns(df_filtered, DISPLAY_DATE_COLUMNS)
    return (df_historical, df_filtered, df_detail_view), None


def _params_hash(params: KpiFilterParams, **extra: str) -> str:
    return filters_hash(
        year=params.year,
        month=params.month,
        period=params.period,
        client=params.client,
        **extra,
    )


def _inbound_summary_for_df(
    df: pd.DataFrame,
    *,
    customer_orders: set[str] | None = None,
) -> dict[str, Any]:
    summary = asn_analysis.calculate_poreference_on_time_summary(
        df,
        order_column="POREFERENCE",
        status_column="ON_TIME",
        type_column="TYPE",
    )
    if customer_orders is None:
        return summary
    return apply_on_time_net(summary, asn_analysis.late_asn_ids(df), customer_orders)


def _tab_charts_payload(
    df_filtered: pd.DataFrame,
    df_historical: pd.DataFrame,
    df_raw: pd.DataFrame,
    *,
    params: KpiFilterParams,
    type_filter: str | None,
) -> dict[str, Any]:
    df_tab = _filter_tab_df(df_filtered, type_filter)
    df_hist = _filter_tab_df(df_historical, type_filter)
    df_raw_tab = _filter_tab_df(df_raw, type_filter)

    try:
        customer_orders = load_customer_responsible_orders("inbound")
    except Exception:
        customer_orders = set()

    summary = _inbound_summary_for_df(df_tab, customer_orders=customer_orders)
    summary_payload = _with_inbound_statuses(summary_dict(summary))
    summary_deltas = build_inbound_summary_deltas(
        df_raw_tab,
        year=params.year,
        month=params.month,
        period=params.period,
        client=params.client,
        summary_current=summary_payload,
        calculate_summary=lambda frame: summary_dict(
            _inbound_summary_for_df(frame, customer_orders=customer_orders)
        ),
    )
    charts = inbound_historical_chart_data(
        df_hist,
        date_column=HISTORICAL_DATE_COLUMN,
        year_filter=params.year,
        type_filter=type_filter,
        client_filter=params.client,
    )
    return {
        "summary": summary_payload,
        "summaryDeltas": summary_deltas,
        "charts": charts,
    }


def build_inbound_meta(user: AppUser) -> dict[str, Any]:
    refresh = get_analytics_refresh_token()
    options = resolve_client_options(get_analytics_client_options(), user)
    return {
        "refreshToken": refresh,
        "clients": options,
        "canSelectDataSource": False,
        "defaultDataSource": "postgresql",
        "lastSync": get_pipeline_last_sync(PIPELINE_MINTSOFT_ASN),
    }


def build_inbound_summary(user: AppUser, params: KpiFilterParams) -> dict[str, Any]:
    refresh = get_analytics_refresh_token()
    try:
        on_time_token = on_time_refresh_token(stream="inbound")
    except Exception:
        on_time_token = "0"
    params_hash = _params_hash(params, section="summary", on_time=on_time_token)

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return err
        assert frames is not None
        _, df_filtered, df_detail_view = frames

        try:
            customer_orders = load_customer_responsible_orders("inbound")
        except Exception:
            customer_orders = set()
        summary_all = _inbound_summary_for_df(df_filtered, customer_orders=customer_orders)
        by_type = asn_analysis.calculate_poreference_on_time_summary_by_type(
            df_filtered,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )
        for type_key, type_summary in by_type.items():
            type_df = df_filtered
            if type_key in {"NORMAL", "RETURN"}:
                type_df = _filter_tab_df(df_filtered, type_key)
            apply_on_time_net(type_summary, asn_analysis.late_asn_ids(type_df), customer_orders)

        help_panels: list[dict[str, str]] = []
        title, body = on_time_gross_net_help()
        help_panels.append({"title": title, "body": body})
        if params.client != "All":
            client_title, client_body = inbound_ontime_help(params.client)
            help_panels.append({"title": client_title, "body": client_body})

        return {
            "empty": False,
            "meta": build_inbound_meta(user),
            "filters": {
                "year": params.year,
                "month": params.month,
                "period": params.period,
                "client": params.client,
                "dataSource": params.data_source,
            },
            "summary": _with_inbound_statuses(summary_dict(summary_all)),
            "summaryByType": {
                "NORMAL": _with_inbound_statuses(summary_dict(by_type.get("NORMAL", EMPTY_SUMMARY))),
                "RETURN": _with_inbound_statuses(summary_dict(by_type.get("RETURN", EMPTY_SUMMARY))),
            },
            "detailTableMeta": {"totalRows": int(len(df_detail_view))},
            "measurementHelp": help_panels,
        }

    return with_kpi_last_sync(
        with_response_cache(
            dataset="inbound",
            section="summary",
            params_hash=params_hash,
            refresh_token=refresh,
            builder=_build,
        ),
        PIPELINE_MINTSOFT_ASN,
    )


def build_inbound_charts(
    user: AppUser,
    params: KpiFilterParams,
    *,
    tab: str = "total",
) -> dict[str, Any]:
    tab_key, type_filter = _resolve_tab(tab)
    refresh = get_analytics_refresh_token()
    try:
        on_time_token = on_time_refresh_token(stream="inbound")
    except Exception:
        on_time_token = "0"
    params_hash = _params_hash(params, section="charts", tab=tab_key, on_time=on_time_token)

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return err
        assert frames is not None
        df_historical, df_filtered, _ = frames
        try:
            df_raw = _load_raw_df()
            tab_payload = _tab_charts_payload(
                df_filtered,
                df_historical,
                df_raw,
                params=params,
                type_filter=type_filter,
            )
        except Exception as exc:
            return {"error": str(exc), "empty": True}

        return {"empty": False, "tabKey": tab_key, "tab": tab_payload}

    return with_response_cache(
        dataset="inbound",
        section="charts",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_inbound_table(
    user: AppUser,
    params: KpiFilterParams,
    *,
    tab: str = "total",
    table: str = "late_asns",
    page: int = 1,
    page_size: int = LATE_TABLE_PAGE_SIZE,
) -> dict[str, Any]:
    tab_key, type_filter = _resolve_tab(tab)
    page = max(1, page)
    page_size = min(max(1, page_size), 200)

    if table not in ("late_asns", "top_products"):
        return {"error": f"Unknown table: {table}", "rows": [], "totalRows": 0}

    refresh = get_analytics_refresh_token()
    try:
        on_time_token = on_time_refresh_token(stream="inbound") if table == "late_asns" else "0"
    except Exception:
        on_time_token = "0"
    params_hash = _params_hash(
        params,
        section="tables",
        tab=tab_key,
        table=table,
        page=str(page),
        page_size=str(page_size),
        on_time=on_time_token,
    )

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return {**err, "rows": [], "totalRows": 0, "page": page, "pageSize": page_size}
        assert frames is not None
        _, df_filtered, _ = frames
        df_tab = _filter_tab_df(df_filtered, type_filter)

        if table == "late_asns":
            late_df = asn_analysis.build_late_asn_table(df_tab, type_filter=None)
            total = int(len(late_df))
            start = (page - 1) * page_size
            page_df = late_df.iloc[start : start + page_size]
            rows = justification_report_headers(
                attach_justifications("inbound", dataframe_to_records(page_df, limit=None))
            )
            result_page = page
            result_page_size = page_size
        else:
            top_df = asn_analysis.build_top_received_products_table(df_tab, type_filter=type_filter)
            total = int(len(top_df))
            rows = dataframe_to_records(top_df, limit=20)
            result_page = 1
            result_page_size = total or page_size

        total_pages = (total + result_page_size - 1) // result_page_size if result_page_size and table == "late_asns" else 1
        return {
            "table": table,
            "tabKey": tab_key,
            "rows": rows,
            "totalRows": total,
            "page": result_page,
            "pageSize": result_page_size,
            "totalPages": total_pages,
        }

    return with_response_cache(
        dataset="inbound",
        section="tables",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_inbound_tables_meta(
    user: AppUser,
    params: KpiFilterParams,
    *,
    tab: str = "total",
) -> dict[str, Any]:
    tab_key, type_filter = _resolve_tab(tab)
    refresh = get_analytics_refresh_token()
    params_hash = _params_hash(params, section="tables_meta", tab=tab_key)

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return err
        assert frames is not None
        _, df_filtered, _ = frames
        df_tab = _filter_tab_df(df_filtered, type_filter)
        late_df = asn_analysis.build_late_asn_table(df_tab, type_filter=None)
        top_df = asn_analysis.build_top_received_products_table(df_tab, type_filter=type_filter)
        return {
            "tabKey": tab_key,
            "lateAsnsMeta": {"totalRows": int(len(late_df))},
            "topProductsMeta": {"totalRows": int(len(top_df))},
        }

    return with_response_cache(
        dataset="inbound",
        section="tables_meta",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_inbound_dashboard(
    user: AppUser,
    params: KpiFilterParams,
    *,
    tab: str = "total",
) -> dict[str, Any]:
    """Legacy aggregator — composes summary + charts for backward compatibility."""
    summary = build_inbound_summary(user, params)
    if summary.get("empty") or summary.get("error"):
        return summary

    charts = build_inbound_charts(user, params, tab=tab)
    if charts.get("error"):
        return charts

    tab_payload = charts.get("tab") or {}
    return {
        **summary,
        "tabKey": charts.get("tabKey", tab),
        "tab": {
            **tab_payload,
            "lateAsns": [],
            "topProducts": [],
        },
    }


def build_inbound_detail_table(
    user: AppUser,
    params: KpiFilterParams,
    *,
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    params.client = enforce_client_for_user(params.client, user)
    params.data_source = "postgresql"
    page = max(1, page)
    page_size = min(max(1, page_size), 200)

    try:
        df_raw = _load_raw_df()
    except Exception as exc:
        return {"error": str(exc), "rows": [], "totalRows": 0, "page": page, "pageSize": page_size}

    if df_raw.empty:
        return {"rows": [], "totalRows": 0, "page": page, "pageSize": page_size, "totalPages": 0}

    df_filtered = _apply_filters(df_raw, params, for_historical=False)
    df_detail_view = col.format_datetime_columns(df_filtered, DISPLAY_DATE_COLUMNS)
    total = int(len(df_detail_view))
    start = (page - 1) * page_size
    page_df = df_detail_view.iloc[start : start + page_size]
    total_pages = (total + page_size - 1) // page_size if page_size else 0

    return {
        "rows": dataframe_to_records(page_df, limit=None),
        "totalRows": total,
        "page": page,
        "pageSize": page_size,
        "totalPages": total_pages,
    }
