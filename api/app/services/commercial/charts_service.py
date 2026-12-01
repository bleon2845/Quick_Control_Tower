"""Commercial charts: deals created + won % + prospecting."""

from __future__ import annotations

from typing import Any

import pandas as pd

from api.app.services.commercial.cache_keys import filters_hash
from api.app.services.commercial.common import BlockFilterParams, CommercialFilterParams
from api.app.services.commercial.data_service import get_commercial_refresh_token, load_commercial_analytics
from api.app.services.commercial.response_cache import with_commercial_cache
from qct.modules.commercial.api import REP_TARGET, TEAM_TARGET, deals_created_rates
from services.commercial_kpi_matrix import (
    apply_calendar_filters,
    apply_probability_filter,
    build_deals_created_rollup,
    build_deals_rollup_by_close,
    build_monthly_gestion_by_owner,
    build_probability_by_date_chart,
    closed_won_lost_in_calendar,
    deals_created_pivot_and_totals,
    prepare_closed_won_lost_pool,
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

# Las metas viven en el dominio. Este módulo no tiene un segundo 80 ni un segundo 20.
DEALS_CREATED_TARGET_TOTAL = TEAM_TARGET
DEALS_CREATED_TARGET_PER_OWNER = REP_TARGET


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


def _serialize_deals_created(
    df: pd.DataFrame,
    freq: str,
    *,
    target_total: int = DEALS_CREATED_TARGET_TOTAL,
    target_per_owner: int = DEALS_CREATED_TARGET_PER_OWNER,
    won_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    empty = {
        "periods": [],
        "totalDeals": [],
        "wonDeals": [],
        "target": target_total,
        "targetPerOwner": target_per_owner,
        "compliancePct": [],
        "teamCompliancePct": [],
        "avgRepCompliancePct": [],
        "wonPct": [],
        "series": [],
    }
    rollup = build_deals_created_rollup(df, freq=freq)  # type: ignore[arg-type]
    if rollup.empty:
        return empty

    pivot, totals_df = deals_created_pivot_and_totals(rollup)
    if pivot.empty or totals_df.empty:
        return empty

    periods = totals_df["period_label"].astype(str).tolist()
    total_deals = [int(v) for v in totals_df["total_deals"].tolist()]

    won_by_period: dict[str, int] = {}
    if won_df is not None and not won_df.empty:
        # Won counts by closing date (aligned with Prospecting Won / Won vs Invoiced).
        won_rollup = build_deals_rollup_by_close(won_df, freq=freq)  # type: ignore[arg-type]
        if not won_rollup.empty:
            _, won_totals = deals_created_pivot_and_totals(won_rollup)
            if not won_totals.empty:
                won_by_period = {
                    str(r["period_label"]): int(r["total_deals"])
                    for _, r in won_totals.iterrows()
                }

    won_deals = [int(won_by_period.get(p, 0)) for p in periods]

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
    return {
        "periods": periods,
        "totalDeals": total_deals,
        "wonDeals": won_deals,
        "target": target_total,
        "targetPerOwner": target_per_owner,
        **deals_created_rates(
            total_deals,
            won_deals,
            [item["data"] for item in series],
            team_target=target_total,
            rep_target=target_per_owner,
        ),
        "series": series,
    }


def build_commercial_charts(params: CommercialFilterParams) -> dict[str, Any]:
    refresh_token = get_commercial_refresh_token()
    params_hash = filters_hash(params.filters_hash())

    def builder() -> dict[str, Any]:
        try:
            raw = load_commercial_analytics(params.open_block, params.closed_block)
        except Exception as exc:
            return {"error": str(exc)}

        empty_created = {
            "periods": [],
            "totalDeals": [],
            "wonDeals": [],
            "target": DEALS_CREATED_TARGET_TOTAL,
            "targetPerOwner": DEALS_CREATED_TARGET_PER_OWNER,
            "compliancePct": [],
            "teamCompliancePct": [],
            "avgRepCompliancePct": [],
            "wonPct": [],
            "series": [],
        }
        empty_prob = {"periods": [], "series": []}

        if raw.empty:
            return {
                "openDealsCreated": empty_created,
                "prospectingByDate": empty_prob,
                "monthlyManagement": {
                    "periods": [],
                    "periodLabels": [],
                    "targetPerOwner": DEALS_CREATED_TARGET_PER_OWNER,
                    "owners": [],
                },
            }

        # Created deals: created_time calendar. Won %: closed-won by closing date.
        calendar_scope = apply_calendar_filters(
            raw,
            year=params.open_block.year,
            month=params.open_block.month,
            day=params.open_block.day,
            stages=None,
        )
        created_freq = "M"
        closed_pool = closed_won_lost_in_calendar(
            raw,
            year=params.open_block.year,
            month=params.open_block.month,
            day=params.open_block.day,
        )
        won_only = (
            closed_pool.loc[closed_pool["_bucket"] == "Cerrado ganado"].copy()
            if not closed_pool.empty and "_bucket" in closed_pool.columns
            else closed_pool.iloc[0:0].copy()
        )

        open_for_prob, _ = split_open_closed(calendar_scope)
        # Closed for prospecting chart: all closed in raw, chart filters by close date.
        _, closed_all = split_open_closed(raw)
        prospecting_freq = params.prospecting_freq if params.prospecting_freq in {"D", "W", "M"} else "D"
        return {
            "openDealsCreated": _serialize_deals_created(
                calendar_scope,
                created_freq,
                won_df=won_only,
            ),
            "prospectingByDate": build_probability_by_date_chart(
                open_for_prob,
                closed_all,
                year=params.open_block.year,
                month=params.open_block.month,
                day=params.open_block.day,
                freq=prospecting_freq,  # type: ignore[arg-type]
            ),
            # Year-only load: month/day filters must NOT shrink this histórico chart.
            "monthlyManagement": build_monthly_gestion_by_owner(
                load_commercial_analytics(
                    BlockFilterParams(
                        year=params.open_block.year,
                        month="Todos",
                        day="Todos",
                        freq="M",
                        probability="Todos",
                    ),
                    BlockFilterParams(
                        year=params.open_block.year,
                        month="Todos",
                        day="Todos",
                        freq="M",
                        probability="Todos",
                    ),
                ),
                year=params.open_block.year,
                month="Todos",
                day="Todos",
                target_per_owner=DEALS_CREATED_TARGET_PER_OWNER,
            ),
        }

    return with_commercial_cache(
        section="charts",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )
