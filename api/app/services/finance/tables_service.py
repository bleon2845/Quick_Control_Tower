"""Finance tables: quotes, customers, commercial, new customers, expanders (paginated)."""

from __future__ import annotations

import logging
from typing import Any, Literal

import pandas as pd

from qct.modules.finance.api import alert_count
from api.app.services.finance.cache_keys import filters_hash
from api.app.services.finance.common import FinanceFilterParams
from api.app.services.finance.response_cache import with_finance_cache
from api.app.services.finance.serialize import df_page_payload
from services.finance_customer_inactive_bl import (
    customer_inactive_bl_for_display,
    filter_customer_inactive_bl,
    load_customer_inactive_bl_snapshot,
    refresh_customer_inactive_bl_snapshot,
)
from services.finance_closed_month import open_finance_month
from services.finance_customer_summary import (
    build_customer_summary_pivot_df,
    customer_summary_pivot_for_display,
    filter_customer_bl_analytics,
    load_customer_summary_source,
)
from services.finance_mom_customers import (
    build_mom_customers_table_df,
    load_open_month_customer_in_progress,
)
from services.finance_multisuser import build_services_summary_from_database
from services.finance_quickapp_quotes_analytics import load_quickapp_quotes_analytics_dataframe
from services.finance_quickapp_quotes_display import (
    build_quotes_bl_ytd_growth_table,
    quotes_bl_ytd_growth_table_for_display,
)
from services.finance_quickbooks_commercial_ytd import (
    build_commercial_ytd_by_bdm,
    build_commercial_ytd_table_with_growth,
    commercial_ytd_table_for_display,
    load_negative_income_transactions_for_display,
)
from services.finance_quickbooks_newcustomer_by_bdm import (
    build_newcustomer_detail_for_display,
    newcustomer_by_bdm_for_display,
)
from services.finance_quickbooks_newcustomer_summary import (
    build_newcustomer_summary_ytd_table,
    newcustomer_summary_table_for_display,
)
from services.finance_register_income import pending_review_for_period
from services.finance_table_totals import (
    append_row_and_column_totals,
    commercial_ytd_summable_columns,
    newcustomer_summable_columns,
)
from services.finance_warehouse_billing import (
    benecasa_receiving_report_for_display,
    build_benecasa_receiving_report,
    warehouse_billing_visible,
)
from services.finance_warehouse_outbound import (
    build_outbound_report,
    outbound_report_for_display,
)
from services.finance_warehouse_storage import (
    build_benecasa_storage_report,
    storage_report_for_display,
)
from services.finance_view_context import get_finance_refresh_token

logger = logging.getLogger(__name__)

TableKey = Literal[
    "quotes",
    "customers",
    "commercial_ytd",
    "newcustomer_ytd",
    "newcustomer_detail",
    "pending_review",
    "mom_customers",
    "inactive_customers",
    "missing_bdm",
    "negative_income",
    "warehouse_asn_pallets",
    "warehouse_storage_locations",
    "warehouse_outbound_orders",
]

TABLE_META_KEYS: dict[TableKey, str] = {
    "quotes": "quotesMeta",
    "customers": "customersMeta",
    "commercial_ytd": "commercialYtdMeta",
    "newcustomer_ytd": "newCustomerYtdMeta",
    "newcustomer_detail": "newCustomerDetailMeta",
    "pending_review": "pendingReviewMeta",
    "mom_customers": "momCustomersMeta",
    "inactive_customers": "inactiveCustomersMeta",
    "missing_bdm": "missingBdmMeta",
    "negative_income": "negativeIncomeMeta",
    "warehouse_asn_pallets": "warehouseAsnPalletsMeta",
    "warehouse_storage_locations": "warehouseStorageLocationsMeta",
    "warehouse_outbound_orders": "warehouseOutboundOrdersMeta",
}


def _filtered_customer_source(params: FinanceFilterParams) -> pd.DataFrame:
    source = load_customer_summary_source()
    if source.empty:
        return source
    year_val = params.year if params.business_line != "All" else None
    month_val = params.month if params.business_line != "All" else None
    return filter_customer_bl_analytics(
        source,
        year=year_val,
        month=month_val,
        bdm=params.bdm,
        customer=params.customer,
        business_line=params.business_line,
    )


def _quotes_table_frames(params: FinanceFilterParams) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    df = load_quickapp_quotes_analytics_dataframe()
    if df.empty:
        return pd.DataFrame(), None
    growth = build_quotes_bl_ytd_growth_table(
        df,
        year=params.year,
        through_month=params.month,
    )
    if growth.empty:
        return pd.DataFrame(), None
    return quotes_bl_ytd_growth_table_for_display(growth), growth.reset_index(drop=True)


def _quotes_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    display, _numeric = _quotes_table_frames(params)
    return display


def _customers_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    filtered = _filtered_customer_source(params)
    if filtered.empty:
        return pd.DataFrame()
    pivot = build_customer_summary_pivot_df(filtered)
    if pivot.empty:
        return pd.DataFrame()
    return customer_summary_pivot_for_display(pivot)


def _assigned_bdm_after_bdm(df: pd.DataFrame) -> pd.DataFrame:
    """Garantiza la columna ASSIGNED BDM inmediatamente después de BDM."""
    if df is None or df.empty:
        return df
    working = df.copy()
    if "ASSIGNED BDM" not in working.columns:
        working["ASSIGNED BDM"] = ""
    columns = [col for col in working.columns if col != "ASSIGNED BDM"]
    if "BDM" not in columns:
        return working
    insert_at = columns.index("BDM") + 1
    columns.insert(insert_at, "ASSIGNED BDM")
    return working.loc[:, columns]


def _mom_customers_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    filtered = _filtered_customer_source(params)
    open_year, open_month = open_finance_month()
    in_progress = pd.DataFrame()
    try:
        in_progress = load_open_month_customer_in_progress(open_year, open_month)
    except Exception:
        logger.exception("Failed to load open-month in-progress for MoM customers")
    overlay = build_mom_customers_table_df(
        filtered,
        year=open_year,
        month=open_month,
        in_progress=in_progress,
    )
    if overlay.empty:
        return overlay
    return _assigned_bdm_after_bdm(customer_summary_pivot_for_display(overlay))


def _commercial_ytd_table_frames(
    params: FinanceFilterParams,
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    ytd = build_commercial_ytd_by_bdm(params.year, params.month, positive_only=True)
    if ytd.empty:
        return pd.DataFrame(), None
    growth_table = build_commercial_ytd_table_with_growth(ytd)
    if growth_table.empty:
        return pd.DataFrame(), None
    growth_with_totals = append_row_and_column_totals(
        growth_table,
        label_column="BDM",
        sum_columns=commercial_ytd_summable_columns(
            list(growth_table.columns),
            label_column="BDM",
        ),
    ).reset_index(drop=True)
    return commercial_ytd_table_for_display(growth_with_totals), growth_with_totals


def _commercial_ytd_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    display, _numeric = _commercial_ytd_table_frames(params)
    return display


def _newcustomer_ytd_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    summary_table = build_newcustomer_summary_ytd_table(params.year, params.month)
    if summary_table.empty:
        return pd.DataFrame()

    columns = list(summary_table.columns)
    summary_with_totals = append_row_and_column_totals(
        summary_table,
        label_column="BDM",
        sum_columns=newcustomer_summable_columns(columns, label_column="BDM"),
        row_total_column=None,
    )
    return newcustomer_summary_table_for_display(summary_with_totals)


def _newcustomer_detail_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    detail = build_newcustomer_detail_for_display(params.year, params.month)
    if detail.empty:
        return pd.DataFrame()
    return newcustomer_by_bdm_for_display(detail)


def _pending_review_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    try:
        validation = build_services_summary_from_database(year=params.year, month=params.month)
    except Exception:
        return pd.DataFrame()
    consolidated = validation.consolidated_register if validation else None
    return pending_review_for_period(
        consolidated if consolidated is not None else pd.DataFrame(),
        year=params.year,
        month=params.month,
    )


def _missing_bdm_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    try:
        validation = build_services_summary_from_database(year=params.year, month=params.month)
    except Exception:
        return pd.DataFrame()
    missing = list(validation.customer_missing or []) if validation else []
    if not missing:
        return pd.DataFrame()
    return pd.DataFrame({"Name Customer": missing})


def _negative_income_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    try:
        return load_negative_income_transactions_for_display(
            year=params.year,
            through_month=params.month,
        )
    except Exception:
        logger.exception("Failed to load negative income transactions")
        return pd.DataFrame()


def _inactive_customers_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    try:
        inactive_df = load_customer_inactive_bl_snapshot()
    except Exception:
        inactive_df = pd.DataFrame()

    analysis_year = params.year
    analysis_month = params.month
    inactive_filtered = (
        inactive_df[
            (inactive_df["analysis_year"] == analysis_year)
            & (inactive_df["analysis_month"] == analysis_month)
        ]
        if not inactive_df.empty
        else inactive_df
    )
    if inactive_filtered.empty:
        try:
            refresh_customer_inactive_bl_snapshot(
                year=analysis_year,
                month=analysis_month,
            )
            inactive_df = load_customer_inactive_bl_snapshot()
            inactive_filtered = (
                inactive_df[
                    (inactive_df["analysis_year"] == analysis_year)
                    & (inactive_df["analysis_month"] == analysis_month)
                ]
                if not inactive_df.empty
                else inactive_df
            )
        except Exception:
            return pd.DataFrame()

    inactive_filtered = filter_customer_inactive_bl(
        inactive_filtered,
        bdm=params.bdm,
        customer=params.customer,
        business_line=params.business_line,
    )
    return _assigned_bdm_after_bdm(customer_inactive_bl_for_display(inactive_filtered))


def _warehouse_asn_pallets_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    if not warehouse_billing_visible(params.business_line):
        return pd.DataFrame()
    report = build_benecasa_receiving_report(
        params.year, params.month, client_key=params.warehouse_client
    )
    return benecasa_receiving_report_for_display(report)


def _warehouse_storage_locations_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    if not warehouse_billing_visible(params.business_line):
        return pd.DataFrame()
    report = build_benecasa_storage_report(
        params.year, params.month, client_key=params.warehouse_client
    )
    return storage_report_for_display(report)


def _warehouse_outbound_orders_table_df(params: FinanceFilterParams) -> pd.DataFrame:
    if not warehouse_billing_visible(params.business_line):
        return pd.DataFrame()
    report = build_outbound_report(
        params.year, params.month, client_key=params.warehouse_client
    )
    return outbound_report_for_display(report)


def _table_frames(
    params: FinanceFilterParams,
    table: TableKey,
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    if table == "quotes":
        return _quotes_table_frames(params)
    if table == "commercial_ytd":
        return _commercial_ytd_table_frames(params)
    return _table_df(params, table), None


def _table_df(params: FinanceFilterParams, table: TableKey) -> pd.DataFrame:
    builders = {
        "quotes": _quotes_table_df,
        "customers": _customers_table_df,
        "commercial_ytd": _commercial_ytd_table_df,
        "newcustomer_ytd": _newcustomer_ytd_table_df,
        "newcustomer_detail": _newcustomer_detail_table_df,
        "pending_review": _pending_review_table_df,
        "mom_customers": _mom_customers_table_df,
        "inactive_customers": _inactive_customers_table_df,
        "missing_bdm": _missing_bdm_table_df,
        "negative_income": _negative_income_table_df,
        "warehouse_asn_pallets": _warehouse_asn_pallets_table_df,
        "warehouse_storage_locations": _warehouse_storage_locations_table_df,
        "warehouse_outbound_orders": _warehouse_outbound_orders_table_df,
    }
    return builders[table](params)


def build_finance_tables_meta(params: FinanceFilterParams) -> dict[str, Any]:
    refresh_token = get_finance_refresh_token()
    params_hash = filters_hash(
        section="tables_meta",
        **{k: str(v) for k, v in params.__dict__.items()},
    )

    def builder() -> dict[str, Any]:
        meta: dict[str, Any] = {}
        for table_key, meta_key in TABLE_META_KEYS.items():
            try:
                df = _table_df(params, table_key)
                meta[meta_key] = {"totalRows": len(df)}
            except Exception:
                logger.exception("Failed to build finance table metadata for %s", table_key)
                meta[meta_key] = {"totalRows": 0}
        meta["alertCount"] = alert_count(
            int(meta["pendingReviewMeta"]["totalRows"]),
            int(meta["missingBdmMeta"]["totalRows"]),
            int(meta["negativeIncomeMeta"]["totalRows"]),
        )
        return meta

    payload = with_finance_cache(
        section="tables_meta",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
        ttl=300,
    )
    pending = int((payload.get("pendingReviewMeta") or {}).get("totalRows") or 0)
    missing = int((payload.get("missingBdmMeta") or {}).get("totalRows") or 0)
    negative = int((payload.get("negativeIncomeMeta") or {}).get("totalRows") or 0)
    payload["alertCount"] = alert_count(pending, missing, negative)
    return payload


def build_finance_table(
    params: FinanceFilterParams,
    *,
    table: TableKey,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    refresh_token = get_finance_refresh_token()
    params_hash = filters_hash(
        section=f"table_{table}",
        page=str(page),
        page_size=str(page_size),
        **{k: str(v) for k, v in params.__dict__.items()},
    )

    def builder() -> dict[str, Any]:
        df, numeric_df = _table_frames(params, table)
        payload = df_page_payload(df, page=page, page_size=page_size, numeric_df=numeric_df)
        payload["table"] = table
        return payload

    return with_finance_cache(
        section=f"table_{table}",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
        ttl=300,
    )
