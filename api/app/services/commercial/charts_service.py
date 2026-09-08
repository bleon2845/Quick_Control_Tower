"""Commercial charts: deals created combo (bar + lines)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from api.app.services.commercial.cache_keys import filters_hash
from api.app.services.commercial.common import BlockFilterParams, CommercialFilterParams
from api.app.services.commercial.data_service import get_commercial_refresh_token, load_commercial_analytics
from api.app.services.commercial.response_cache import with_commercial_cache
from services.commercial_kpi_matrix import (
    apply_calendar_filters,
    apply_probability_filter,
    build_deals_created_rollup,
    build_probability_by_date_chart,
    deals_created_pivot_and_totals,
    prepare_closed_won_lost_pool,
    prepare_open_funnel_pool,
    split_open_closed,
)

_PALETTE = (
    "#5B9BD5",
    "#70AD47",
    "#FDD402",
    "#ED7D31",
    "#A5A5A5",
    "#4472C4",
    "#264478",
    "#9E480E",
)


def _block_df(raw: pd.DataFrame, block: BlockFilterParams, *, mode: str) -> pd.DataFrame:
    filtered = apply_calendar_filters(
        raw,
        year=block.year,
        month=block.month,
        day=block.day,
        stages=None,
    )
    if mode == "open":
        filtered = apply_probability_filter(filtered, block.probability)
    open_part, closed_part = split_open_closed(filtered)
    if mode == "open":
        return open_part
    pool = prepare_closed_won_lost_pool(closed_part)
    return pool if not pool.empty else closed_part


def _serialize_deals_created(df: pd.DataFrame, freq: str) -> dict[str, Any]:
    rollup = build_deals_created_rollup(df, freq=freq)  # type: ignore[arg-type]
    if rollup.empty:
        return {"periods": [], "totalDeals": [], "series": []}

    pivot, totals_df = deals_created_pivot_and_totals(rollup)
    if pivot.empty or totals_df.empty:
        return {"periods": [], "totalDeals": [], "series": []}

    periods = totals_df["period_label"].astype(str).tolist()
    total_deals = [int(v) for v in totals_df["total_deals"].tolist()]
    series: list[dict[str, Any]] = []
    for i, owner in enumerate(pivot.columns):
        color = _PALETTE[i % len(_PALETTE)]
        series.append(
            {
                "name": str(owner),
                "data": [int(v) for v in pivot[owner].astype(int).tolist()],
                "color": color,
            }
        )
    return {"periods": periods, "totalDeals": total_deals, "series": series}


def build_commercial_charts(params: CommercialFilterParams) -> dict[str, Any]:
    refresh_token = get_commercial_refresh_token()
    params_hash = filters_hash(params.filters_hash())

    def builder() -> dict[str, Any]:
        try:
            raw = load_commercial_analytics(params.open_block, params.closed_block)
        except Exception as exc:
            return {"error": str(exc)}

        if raw.empty:
            empty_created = {"periods": [], "totalDeals": [], "series": []}
            empty_prob = {"periods": [], "series": []}
            return {
                "openDealsCreated": empty_created,
                "closedDealsCreated": empty_created,
                "prospectingByDate": empty_prob,
            }

        open_df = _block_df(raw, params.open_block, mode="open")
        closed_df = _block_df(raw, params.closed_block, mode="closed")
        # Prospecting chart: open + closed under Open calendar; grain D/W/M (Y → M).
        open_cal = apply_calendar_filters(
            raw,
            year=params.open_block.year,
            month=params.open_block.month,
            day=params.open_block.day,
            stages=None,
        )
        open_for_prob, closed_for_prob = split_open_closed(open_cal)
        prospecting_freq = params.prospecting_freq if params.prospecting_freq in {"D", "W", "M"} else "D"
        return {
            "openDealsCreated": _serialize_deals_created(open_df, params.open_block.freq),
            "closedDealsCreated": _serialize_deals_created(closed_df, params.closed_block.freq),
            "prospectingByDate": build_probability_by_date_chart(
                open_for_prob,
                closed_for_prob,
                year=params.open_block.year,
                month=params.open_block.month,
                day=params.open_block.day,
                freq=prospecting_freq,  # type: ignore[arg-type]
            ),
        }

    return with_commercial_cache(
        section="charts",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )
