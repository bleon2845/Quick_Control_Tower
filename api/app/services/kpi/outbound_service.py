"""Outbound KPI dashboard — wraps existing ``services/`` analytics."""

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
from services import filters
from services import out_analysis
from services.app_auth_store import AppUser
from services.constants.outbound_constants import HISTORICAL_DATE_COLUMN
from services.etl.mintsoft_orders_analytics_transform import (
    get_analytics_client_options,
    get_analytics_refresh_token,
    load_analytics_dataframe,
)
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ORDERS, get_pipeline_last_sync
from services.kpi_chart_data import (
    outbound_channel_pie,
    outbound_monthly_despatched_series,
    outbound_top10_clients_landers,
    outbound_volume_pallets_series,
    outbound_volume_series,
    outbound_weekday_series,
)
from services.kpi_help_text import (
    in_full_gross_net_help,
    on_time_gross_net_help,
    outbound_cutoff_help,
    outbound_ontime_help,
)
from services.kpi_in_full import in_full_refresh_token, load_in_full_novedad_records, load_in_full_order_keys
from services.kpi_on_time import (
    apply_on_time_net,
    attach_justifications,
    justification_report_headers,
    load_customer_responsible_orders,
    on_time_refresh_token,
)
from services.kpi_in_full_analysis import build_in_full_dashboard, paginate_in_full_detail
from qct.modules.warehouse.api import with_compliance_statuses
from services.kpi_json import dataframe_to_records, summary_dict
from services.outbound_summary_deltas import build_outbound_summary_deltas

EMPTY_SUMMARY: dict[str, Any] = {
    "total_orders": 0,
    "on_time_orders": 0,
    "late_orders": 0,
    "on_time_pct": 0,
    "late_pct": 0,
    "cutoff_on_time_orders": 0,
    "cutoff_late_orders": 0,
    "cutoff_on_time_pct": 0,
    "cutoff_late_pct": 0,
    "in_full_issue_orders": 0,
    "in_full_orders": 0,
    "in_full_pct": 0,
    "on_time_net_orders": 0,
    "on_time_net_pct": 0,
    "late_net_orders": 0,
    "late_net_pct": 0,
    "on_time_customer_excused": 0,
    "in_full_net_issue_orders": 0,
    "in_full_net_orders": 0,
    "in_full_net_pct": 0,
    "total_lines": 0,
    "avg_lines_per_order": 0,
    "total_quantity": 0,
    "avg_quantity_per_order": 0,
}

LATE_TABLE_PAGE_SIZE = 100


def _format_detail_view(df: pd.DataFrame) -> pd.DataFrame:
    view = df.copy()
    datetime_columns = [
        "ATNEWDATE",
        "ORDERDATE",
        "DESPATCHDATE",
        "REQUIREDDESPATCHDATE",
        "PICKINGSTARTTIME",
        "PICKINGFINISHTIME",
        "PICKINGFINISHTIME_EFFECTIVE",
        "START_REFERENCE_DATE",
    ]
    for col_name in datetime_columns:
        if col_name in view.columns:
            parsed = pd.to_datetime(view[col_name], errors="coerce")
            view[col_name] = parsed.dt.strftime("%m/%d/%Y %H:%M").fillna("")
    return view


def _load_raw_df(params: KpiFilterParams) -> pd.DataFrame:
    """Load outbound analytics for year+client in SQL (month/period applied later in pandas)."""
    variant = f"y={params.year}|c={params.client}"
    return get_cached_analytics(
        "outbound",
        loader=lambda: load_analytics_dataframe(year=params.year, client=params.client),
        refresh_token_fn=get_analytics_refresh_token,
        variant=variant,
    )


def _finalize_views(
    df: pd.DataFrame, params: KpiFilterParams
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df_before = df.copy()

    df_complete = filters.apply_analysis_filters(
        df,
        month_filter=params.month,
        client_filter=params.client,
        period_filter="All",
        date_column=HISTORICAL_DATE_COLUMN,
        client_column="CLIENTSHORTNAME",
        year_filter=params.year,
    )

    df_monthly = filters.apply_analysis_filters(
        df_before,
        month_filter="All",
        client_filter=params.client,
        period_filter="All",
        date_column=HISTORICAL_DATE_COLUMN,
        client_column="CLIENTSHORTNAME",
        year_filter=params.year,
    )

    df_volume = filters.apply_analysis_filters(
        df_before,
        month_filter="All",
        client_filter=params.client,
        period_filter="All",
        date_column=HISTORICAL_DATE_COLUMN,
        client_column="CLIENTSHORTNAME",
        year_filter=params.year,
    )

    df_view = _format_detail_view(df_complete)
    return df_complete, df_monthly, df_volume, df_view


def _params_hash(params: KpiFilterParams, **extra: str) -> str:
    return filters_hash(
        year=params.year,
        month=params.month,
        period=params.period,
        client=params.client,
        **extra,
    )


def _load_frames(
    user: AppUser,
    params: KpiFilterParams,
) -> tuple[tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame] | None, dict[str, Any] | None]:
    params.client = enforce_client_for_user(params.client, user)
    params.data_source = "postgresql"

    try:
        df_raw = _load_raw_df(params)
    except Exception as exc:
        return None, {"error": str(exc), "empty": True}

    if df_raw.empty:
        return None, {
            "empty": True,
            "message": "mintsoft_orders_analytics is empty. Run: python -m services.etl.sync_mintsoft_orders",
            "meta": build_outbound_meta(user),
        }

    return _finalize_views(df_raw, params), None


def build_outbound_meta(user: AppUser) -> dict[str, Any]:
    refresh = get_analytics_refresh_token()
    options = resolve_client_options(get_analytics_client_options(), user)
    return {
        "refreshToken": refresh,
        "clients": options,
        "canSelectDataSource": False,
        "defaultDataSource": "postgresql",
        "lastSync": get_pipeline_last_sync(PIPELINE_MINTSOFT_ORDERS),
    }


def build_outbound_summary(user: AppUser, params: KpiFilterParams) -> dict[str, Any]:
    refresh = get_analytics_refresh_token()
    try:
        in_full_token = in_full_refresh_token()
    except Exception:
        in_full_token = "0"
    try:
        on_time_token = on_time_refresh_token(stream="outbound")
    except Exception:
        on_time_token = "0"
    params_hash = _params_hash(
        params,
        section="summary",
        in_full=in_full_token,
        on_time=on_time_token,
        join="gross-net-v1",
    )

    def _build() -> dict[str, Any]:
        params.client = enforce_client_for_user(params.client, user)
        try:
            df_raw = _load_raw_df(params)
        except Exception as exc:
            return {"error": str(exc), "empty": True}

        if df_raw.empty:
            return {
                "empty": True,
                "message": "mintsoft_orders_analytics is empty. Run: python -m services.etl.sync_mintsoft_orders",
                "meta": build_outbound_meta(user),
            }

        df_complete, _, _, df_view = _finalize_views(df_raw, params)
        try:
            in_full_keys = load_in_full_order_keys(customer=params.client)
            in_full_net_keys = load_in_full_order_keys(
                customer=params.client,
                exclude_customer_responsible=True,
            )
        except Exception:
            in_full_keys = set()
            in_full_net_keys = set()
        try:
            customer_orders = load_customer_responsible_orders("outbound")
        except Exception:
            customer_orders = set()

        def _calc_summary(frame: pd.DataFrame) -> dict[str, Any]:
            if frame.empty:
                return EMPTY_SUMMARY.copy()
            summary = out_analysis.calculate_despatched_ontime_summary(
                frame,
                order_column="ORDERNUMBER",
                status_column="ORDER_STATUS_NAME",
                ontime_column="ONTIME",
                quantity_column="ITEM_QUANTITY",
                despatched_value="DESPATCHED",
                in_full_keys=in_full_keys,
            )
            total = int(summary.get("total_orders") or 0)
            net_issues = out_analysis.count_in_full_orders(frame, in_full_keys=in_full_net_keys)
            net_in_full = max(total - net_issues, 0)
            summary["in_full_net_issue_orders"] = net_issues
            summary["in_full_net_orders"] = net_in_full
            summary["in_full_net_pct"] = round((net_in_full / total) * 100, 1) if total else 0
            apply_on_time_net(
                summary,
                out_analysis.late_ontime_order_ids(frame),
                customer_orders,
            )
            return summary

        summary = _calc_summary(df_complete) if not df_complete.empty else EMPTY_SUMMARY.copy()

        summary_deltas = build_outbound_summary_deltas(
            df_raw,
            year=params.year,
            month=params.month,
            period=params.period,
            client=params.client,
            summary_current=summary,
            calculate_summary=_calc_summary,
        )

        process_metrics = (
            out_analysis.calculate_outbound_process_time_summary(
                df_complete,
                status_column="ORDER_STATUS_NAME",
                despatched_value="DESPATCHED",
                start_operation_days_column="TIMESTARTPICKING_DAYS",
                start_operation_hours_column="TIMESTARTPICKING_HOURS",
                picking_days_column="TOTALTIMEPICKING_DAYS",
                picking_hours_column="TOTALTIMEPICKING_HOURS",
                stage_days_column="TIMESTAGE_DAYS",
                stage_hours_column="TIMESTAGE_HOURS",
                process_days_column="PROCESSCOMPLETE_DAYS",
                process_hours_column="PROCESSCOMPLETE_HOURS",
            )
            if not df_complete.empty
            else {}
        )

        help_panels: list[dict[str, str]] = []
        for title, body in (on_time_gross_net_help(), in_full_gross_net_help()):
            help_panels.append({"title": title, "body": body})
        if params.client != "All":
            t, b = outbound_ontime_help(params.client)
            help_panels.append({"title": t, "body": b})
            if params.client.upper() == "LANDERS":
                t2, b2 = outbound_cutoff_help()
                help_panels.append({"title": t2, "body": b2})

        return {
            "empty": False,
            "meta": build_outbound_meta(user),
            "filters": {
                "year": params.year,
                "month": params.month,
                "period": params.period,
                "client": params.client,
                "dataSource": params.data_source,
            },
            "summary": with_compliance_statuses(summary_dict(summary)),
            "summaryDeltas": summary_deltas,
            "processMetrics": {
                k: summary_dict(v) if isinstance(v, dict) else v for k, v in process_metrics.items()
            },
            "measurementHelp": help_panels,
            "detailTableMeta": {"totalRows": int(len(df_view))},
        }

    return with_kpi_last_sync(
        with_response_cache(
            dataset="outbound",
            section="summary",
            params_hash=params_hash,
            refresh_token=refresh,
            builder=_build,
        ),
        PIPELINE_MINTSOFT_ORDERS,
    )


def build_outbound_charts(user: AppUser, params: KpiFilterParams) -> dict[str, Any]:
    refresh = get_analytics_refresh_token()
    try:
        in_full_token = in_full_refresh_token()
    except Exception:
        in_full_token = "0"
    params_hash = _params_hash(params, section="charts", in_full=in_full_token, join="monthly-status-v1")

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return err
        assert frames is not None
        df_complete, df_monthly, df_volume, _ = frames
        client_key = params.client.upper()
        is_landers = client_key == "LANDERS"
        is_benecasa = client_key == "BENECASA"
        try:
            records = load_in_full_novedad_records(customer=params.client)
        except Exception:
            records = []
        in_full = build_in_full_dashboard(
            df_complete=df_complete,
            df_monthly=df_monthly,
            df_raw=df_monthly,
            records=records,
            year=params.year,
            month=params.month,
            period=params.period,
            client=params.client,
        )

        return {
            "empty": False,
            "monthlyDespatched": outbound_monthly_despatched_series(
                df_monthly,
                client_filter=params.client,
                year_filter=params.year,
            ),
            "volumeTrends": outbound_volume_series(df_volume),
            "volumePallets": (
                outbound_volume_pallets_series(df_complete, df_volume)
                if is_benecasa
                else {"monthly": [], "daily": []}
            ),
            "channelPie": outbound_channel_pie(df_complete),
            "weekday": outbound_weekday_series(df_complete),
            "top10Clients": outbound_top10_clients_landers(df_complete) if is_landers else [],
            "inFull": in_full,
        }

    return with_response_cache(
        dataset="outbound",
        section="charts",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_outbound_table(
    user: AppUser,
    params: KpiFilterParams,
    *,
    table: str = "late_ontime",
    page: int = 1,
    page_size: int = LATE_TABLE_PAGE_SIZE,
) -> dict[str, Any]:
    page = max(1, page)
    page_size = min(max(1, page_size), 200)

    if table not in ("late_ontime", "late_cutoff"):
        return {"error": f"Unknown table: {table}", "rows": [], "totalRows": 0}

    refresh = get_analytics_refresh_token()
    try:
        on_time_token = on_time_refresh_token(stream="outbound") if table == "late_ontime" else "0"
    except Exception:
        on_time_token = "0"
    params_hash = _params_hash(
        params,
        section="tables",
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
        df_complete, _, _, _ = frames

        if table == "late_ontime":
            table_df = out_analysis.build_late_ontime_orders_table(df_complete)
        else:
            table_df = out_analysis.build_late_cutoff_orders_table(df_complete)

        total = int(len(table_df))
        start = (page - 1) * page_size
        page_df = table_df.iloc[start : start + page_size]
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        rows = dataframe_to_records(page_df, limit=None)
        if table == "late_ontime":
            rows = justification_report_headers(attach_justifications("outbound", rows))

        return {
            "table": table,
            "rows": rows,
            "totalRows": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": total_pages,
        }

    return with_response_cache(
        dataset="outbound",
        section="tables",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_outbound_tables_meta(user: AppUser, params: KpiFilterParams) -> dict[str, Any]:
    refresh = get_analytics_refresh_token()
    params_hash = _params_hash(params, section="tables_meta")

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return err
        assert frames is not None
        df_complete, _, _, _ = frames
        late_ontime = out_analysis.build_late_ontime_orders_table(df_complete)
        late_cutoff = out_analysis.build_late_cutoff_orders_table(df_complete)
        return {
            "lateOnTimeMeta": {"totalRows": int(len(late_ontime))},
            "lateCutoffMeta": {"totalRows": int(len(late_cutoff))},
        }

    return with_response_cache(
        dataset="outbound",
        section="tables_meta",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_outbound_dashboard(user: AppUser, params: KpiFilterParams) -> dict[str, Any]:
    """Legacy aggregator for backward compatibility."""
    summary = build_outbound_summary(user, params)
    if summary.get("empty") or summary.get("error"):
        return summary
    charts = build_outbound_charts(user, params)
    if charts.get("error"):
        return charts
    return {
        **summary,
        **{k: v for k, v in charts.items() if k not in ("empty", "error")},
        "lateOnTimeOrders": [],
        "lateCutoffOrders": [],
    }


def build_outbound_detail_table(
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
        df_raw = _load_raw_df(params)
    except Exception as exc:
        return {"error": str(exc), "rows": [], "totalRows": 0, "page": page, "pageSize": page_size}

    if df_raw.empty:
        return {"rows": [], "totalRows": 0, "page": page, "pageSize": page_size, "totalPages": 0}

    _, _, _, df_view = _finalize_views(df_raw, params)
    total = int(len(df_view))
    start = (page - 1) * page_size
    page_df = df_view.iloc[start : start + page_size]
    total_pages = (total + page_size - 1) // page_size if page_size else 0

    return {
        "rows": dataframe_to_records(page_df, limit=None),
        "totalRows": total,
        "page": page,
        "pageSize": page_size,
        "totalPages": total_pages,
    }


def _in_full_filter_value(value: str | None) -> str:
    text = (value or "").strip()
    return text or "All"


def build_outbound_in_full_analysis(
    user: AppUser,
    params: KpiFilterParams,
    *,
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
) -> dict[str, Any]:
    try:
        in_full_token = in_full_refresh_token()
    except Exception:
        in_full_token = "0"
    refresh = f"{get_analytics_refresh_token()}|{in_full_token}"
    issue_type = _in_full_filter_value(issue_type)
    responsible = _in_full_filter_value(responsible)
    status = _in_full_filter_value(status)
    params_hash = _params_hash(
        params,
        section="in_full_analysis",
        in_full=in_full_token,
        type=issue_type,
        responsible=responsible,
        status=status,
    )

    def _build() -> dict[str, Any]:
        frames, err = _load_frames(user, params)
        if err:
            return {
                **err,
                "shortage": {"orders": 0, "pct": 0, "totalOrders": 0},
                "overage": {"orders": 0, "pct": 0, "totalOrders": 0},
                "deltas": {},
                "monthly": [],
                "shareByType": [],
                "shareByResponsible": [],
                "shareByStatus": [],
                "filterOptions": {"types": [], "responsibles": [], "statuses": []},
                "totalRows": 0,
            }
        assert frames is not None
        df_complete, df_monthly, _, _ = frames
        try:
            records = load_in_full_novedad_records(customer=params.client)
        except Exception:
            records = []
        df_raw = _load_raw_df(params)
        return build_in_full_dashboard(
            df_complete=df_complete,
            df_monthly=df_monthly,
            df_raw=df_raw,
            records=records,
            year=params.year,
            month=params.month,
            period=params.period,
            client=params.client,
            issue_type=issue_type,
            responsible=responsible,
            status=status,
        )

    return with_response_cache(
        dataset="outbound",
        section="in_full_analysis",
        params_hash=params_hash,
        refresh_token=refresh,
        builder=_build,
    )


def build_outbound_in_full_detail(
    user: AppUser,
    params: KpiFilterParams,
    *,
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    page = max(1, page)
    page_size = min(max(1, page_size), 500)
    frames, err = _load_frames(user, params)
    if err:
        return {**err, "rows": [], "totalRows": 0, "page": page, "pageSize": page_size, "totalPages": 0}
    assert frames is not None
    df_complete, _, _, _ = frames
    try:
        records = load_in_full_novedad_records(customer=params.client)
    except Exception:
        records = []
    return paginate_in_full_detail(
        df_complete=df_complete,
        records=records,
        issue_type=_in_full_filter_value(issue_type),
        responsible=_in_full_filter_value(responsible),
        status=_in_full_filter_value(status),
        page=page,
        page_size=page_size,
    )
