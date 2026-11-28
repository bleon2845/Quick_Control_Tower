"""Commercial tables: priority work, pivots, won/lost, detail (paginated)."""

from __future__ import annotations

from typing import Any, Literal

import pandas as pd

from api.app.services.commercial.cache_keys import filters_hash
from api.app.services.commercial.common import BlockFilterParams, CommercialFilterParams
from api.app.services.commercial.data_service import get_commercial_refresh_token, load_commercial_analytics
from api.app.services.commercial.response_cache import with_commercial_cache
from api.app.services.finance.serialize import df_page_payload
from qct.modules.commercial.api import probability_status_column
from services.commercial_kpi_matrix import (
    apply_calendar_filters,
    apply_probability_filter,
    build_owner_line_heatmap,
    build_owner_line_heatmap_export,
    closed_won_lost_in_calendar,
    enrich_deals_for_display,
    prepare_closed_deals_ranked,
    prepare_closed_won_lost_pool,
    prepare_open_funnel_pool,
    prepare_priority_work_open,
    split_open_closed,
)

TableKey = Literal[
    "priority_work",
    "business_line_open",
    "business_line_closed",
    "won_accounts",
    "lost_accounts",
    "open_detail",
    "closed_detail",
]

TABLE_META_KEYS: dict[TableKey, str] = {
    "priority_work": "priorityWorkMeta",
    "business_line_open": "businessLineOpenMeta",
    "business_line_closed": "businessLineClosedMeta",
    "won_accounts": "wonAccountsMeta",
    "lost_accounts": "lostAccountsMeta",
    "open_detail": "openDetailMeta",
    "closed_detail": "closedDetailMeta",
}

_VERIFICATION_COLUMNS = [
    "account_name",
    "deal_name",
    "owner_name",
    "stage",
    "amount",
    "business_line_normalized",
    "created_time",
    "stage_modified_time",
    "days_open",
    "days_to_close",
    "probability",
]


def _block_filtered(raw: pd.DataFrame, block: BlockFilterParams, *, mode: str) -> pd.DataFrame:
    filtered = apply_calendar_filters(
        raw,
        year=block.year,
        month=block.month,
        day=block.day,
        stages=None,
    )
    if mode == "open":
        filtered = apply_probability_filter(filtered, block.probability)
    return filtered


def _open_closed_parts(raw: pd.DataFrame, params: CommercialFilterParams) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Open: created_time (+ probability). Closed/Won/Lost: closing date.
    open_filtered = _block_filtered(raw, params.open_block, mode="open")
    open_part, _ = split_open_closed(open_filtered)
    closed_part = closed_won_lost_in_calendar(
        raw,
        year=params.closed_block.year,
        month=params.closed_block.month,
        day=params.closed_block.day,
    )
    return open_part, closed_part


def _priority_work_df(open_part: pd.DataFrame) -> pd.DataFrame:
    """Priority Work: todos los deals abiertos del filtro de calendario (sin filtro probabilidad)."""
    df = prepare_priority_work_open(open_part, limit=None)
    if df.empty:
        return df
    rename = {
        "account_name": "Account",
        "owner_name": "Comercial",
        "amount": "Amount",
        "business_line": "Business Line",
        "days_open": "Días abiertos",
        "probability_pct": "Probability %",
        "stage": "Stage",
        "created_time": "Created",
    }
    return df.rename(columns={k: v for k, v in rename.items() if k in df.columns})


def _priority_work_source(raw: pd.DataFrame, params: CommercialFilterParams) -> pd.DataFrame:
    """Calendario Open Operation, todos los stages abiertos, sin filtro de probabilidad."""
    filtered = apply_calendar_filters(
        raw,
        year=params.open_block.year,
        month=params.open_block.month,
        day=params.open_block.day,
        stages=None,
    )
    open_part, _ = split_open_closed(filtered)
    return open_part


def _won_lost_df(closed_part: pd.DataFrame, *, won: bool) -> pd.DataFrame:
    # closed_part already comes from closed_won_lost_in_calendar (has _bucket).
    pool = closed_part if "_bucket" in closed_part.columns else prepare_closed_won_lost_pool(closed_part)
    df = prepare_closed_deals_ranked(pool, won=won)
    if df.empty:
        return df
    return df.rename(
        columns={
            "account_name": "Account",
            "business_line": "Línea de negocio",
            "owner_name": "Comercial",
            "deal_name": "Deal",
            "amount": "Amount",
        }
    )


def _detail_df(part: pd.DataFrame) -> pd.DataFrame:
    enriched = enrich_deals_for_display(part)
    if enriched.empty:
        return enriched
    cols = [c for c in _VERIFICATION_COLUMNS if c in enriched.columns]
    return enriched[cols]


def _business_line_heatmap(params: CommercialFilterParams, *, open_funnel: bool) -> dict[str, object]:
    raw = load_commercial_analytics(params.open_block, params.closed_block)
    if raw.empty:
        return build_owner_line_heatmap(pd.DataFrame())
    open_part, closed_part = _open_closed_parts(raw, params)
    pool = prepare_open_funnel_pool(open_part) if open_funnel else closed_part
    return build_owner_line_heatmap(pool)


def _table_df(params: CommercialFilterParams, table: TableKey) -> pd.DataFrame:
    if table in ("business_line_open", "business_line_closed"):
        matrix = _business_line_heatmap(params, open_funnel=table == "business_line_open")
        return build_owner_line_heatmap_export(matrix)

    raw = load_commercial_analytics(params.open_block, params.closed_block)
    if raw.empty:
        return pd.DataFrame()

    open_part, closed_part = _open_closed_parts(raw, params)

    if table == "priority_work":
        return _priority_work_df(_priority_work_source(raw, params))
    if table == "won_accounts":
        return _won_lost_df(closed_part, won=True)
    if table == "lost_accounts":
        return _won_lost_df(closed_part, won=False)
    if table == "open_detail":
        return _detail_df(open_part)
    if table == "closed_detail":
        return _detail_df(closed_part)
    return pd.DataFrame()


def _probability_status_page(df: pd.DataFrame, *, page: int, page_size: int) -> list[str | None]:
    """La escala sale de la columna completa. La página solo recorta el resultado."""
    column = "Probability %"
    if df is None or df.empty or column not in df.columns:
        return []
    statuses = probability_status_column(df[column].tolist())
    start = max(0, (page - 1) * page_size)
    end = start + page_size
    return statuses[start:end]


def build_commercial_tables_meta(params: CommercialFilterParams) -> dict[str, Any]:
    refresh_token = get_commercial_refresh_token()
    params_hash = filters_hash(params.filters_hash())

    def builder() -> dict[str, Any]:
        meta: dict[str, Any] = {}
        for key, meta_key in TABLE_META_KEYS.items():
            try:
                df = _table_df(params, key)
                meta[meta_key] = {"totalRows": int(len(df))}
            except Exception:
                meta[meta_key] = {"totalRows": 0}
        return meta

    return with_commercial_cache(
        section="tables_meta",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )


def build_commercial_table(
    params: CommercialFilterParams,
    *,
    table: TableKey,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    refresh_token = get_commercial_refresh_token()
    params_hash = filters_hash(f"{params.filters_hash()}|{table}|{page}|{page_size}")

    def builder() -> dict[str, Any]:
        if table in ("business_line_open", "business_line_closed"):
            matrix = _business_line_heatmap(params, open_funnel=table == "business_line_open")
            df = build_owner_line_heatmap_export(matrix)
            payload = df_page_payload(df, page=page, page_size=page_size)
            payload["heatmap"] = True
            payload["heatmapMatrix"] = matrix
            return payload
        df = _table_df(params, table)
        payload = df_page_payload(df, page=page, page_size=page_size)
        if table == "priority_work":
            payload["probabilityStatus"] = _probability_status_page(
                df, page=page, page_size=page_size
            )
        return payload

    return with_commercial_cache(
        section=f"table_{table}",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
        ttl=120,
    )
