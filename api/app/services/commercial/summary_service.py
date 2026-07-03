"""Commercial summary: funnel cards and sales rankings."""

from __future__ import annotations

from typing import Any

import pandas as pd

from api.app.services.commercial.cache_keys import filters_hash
from api.app.services.commercial.common import BlockFilterParams, CommercialFilterParams
from api.app.services.commercial.data_service import get_commercial_refresh_token, load_commercial_analytics
from api.app.services.commercial.response_cache import with_commercial_cache
from services.commercial_kpi_matrix import (
    apply_calendar_filters,
    build_closed_won_lost_cards,
    build_funnel_stage_cards,
    build_sales_ranking_by_owner,
    prepare_closed_won_lost_pool,
    prepare_open_funnel_pool,
    split_open_closed,
)


def _serialize_owners(owners: list[tuple[str, float]] | list) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in owners[:10]:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            out.append({"name": str(item[0]), "pct": float(item[1])})
    return out


def _serialize_funnel_cards(cards: list[dict[str, object]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for card in cards:
        result.append(
            {
                "stage": str(card.get("stage", "")),
                "count": int(card.get("count", 0)),
                "pctOfPool": float(card.get("pct_of_pool", 0.0)),
                "amountInStage": float(card.get("amount_in_stage", 0.0)),
                "pctAmountOfPool": float(card.get("pct_amount_of_pool", 0.0)),
                "owners": _serialize_owners(list(card.get("owners") or [])),
                "ownersAmount": _serialize_owners(list(card.get("owners_amount") or [])),
            }
        )
    return result


def _serialize_ranking(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df.empty:
        return []
    rows: list[dict[str, Any]] = []
    for _, row in df.head(12).iterrows():
        rows.append(
            {
                "rank": int(row["rank"]),
                "ownerName": str(row["owner_name"]),
                "totalAmount": float(row["total_amount"]),
                "dealCount": int(row["deal_count"]),
            }
        )
    return rows


def _block_filtered_df(raw: pd.DataFrame, block: BlockFilterParams) -> pd.DataFrame:
    return apply_calendar_filters(
        raw,
        year=block.year,
        month=block.month,
        day=block.day,
        stages=None,
    )


def _build_block_summary(raw: pd.DataFrame, block: BlockFilterParams, *, mode: str) -> dict[str, Any]:
    filtered = _block_filtered_df(raw, block)
    open_part, closed_part = split_open_closed(filtered)

    if mode == "open":
        pool = prepare_open_funnel_pool(open_part)
        funnel_cards = build_funnel_stage_cards(pool)
        ranking = build_sales_ranking_by_owner(open_part)
        return {
            "openFunnelCards": _serialize_funnel_cards(funnel_cards),
            "openRanking": _serialize_ranking(ranking),
            "openDealCount": int(len(open_part)),
            "openFunnelDealCount": int(len(pool)),
        }

    pool = prepare_closed_won_lost_pool(closed_part)
    funnel_cards = build_closed_won_lost_cards(pool)
    ranking = build_sales_ranking_by_owner(closed_part)
    return {
        "closedFunnelCards": _serialize_funnel_cards(funnel_cards),
        "closedRanking": _serialize_ranking(ranking),
        "closedDealCount": int(len(closed_part)),
        "closedPoolDealCount": int(len(pool)),
        "closedPoolWarning": bool(closed_part.shape[0] > 0 and pool.empty),
    }


def build_commercial_summary(params: CommercialFilterParams) -> dict[str, Any]:
    refresh_token = get_commercial_refresh_token()
    params_hash = filters_hash(params.filters_hash())

    def builder() -> dict[str, Any]:
        try:
            raw = load_commercial_analytics(params.open_block, params.closed_block)
        except Exception as exc:
            return {"empty": True, "error": str(exc)}

        if raw.empty:
            return {
                "empty": True,
                "message": "No data in bigin_deal_analytics. Run sync_bigin_deals ETL.",
            }

        open_summary = _build_block_summary(raw, params.open_block, mode="open")
        closed_summary = _build_block_summary(raw, params.closed_block, mode="closed")
        return {
            "empty": False,
            **open_summary,
            **closed_summary,
        }

    return with_commercial_cache(
        section="summary",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )
