"""Commercial summary: funnel cards and sales rankings."""

from __future__ import annotations

from typing import Any

import pandas as pd

from api.app.services.commercial.cache_keys import filters_hash
from api.app.services.commercial.common import BlockFilterParams, CommercialFilterParams
from api.app.services.commercial.data_service import get_commercial_refresh_token, load_commercial_analytics
from api.app.services.commercial.response_cache import with_commercial_cache
from api.app.services.commercial.prospecting_service import build_prospecting_sync_stats
from api.app.services.commercial.activity_service import build_commercial_activity
from api.app.services.commercial.won_invoiced_service import build_won_vs_invoiced_rows
from services.commercial_kpi_matrix import (
    apply_calendar_filters,
    apply_probability_filter,
    build_closed_won_lost_cards,
    build_funnel_stage_cards,
    build_pipeline_by_owner,
    build_prospecting_probability_cards,
    build_sales_ranking_by_owner,
    build_summary_deals_cards,
    closed_won_lost_in_calendar,
    prepare_closed_won_lost_pool,
    prepare_open_funnel_pool,
    split_open_closed,
)


def _serialize_owners(owners: list[tuple[str, float]] | list) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in owners[:10]:
        if isinstance(item, dict):
            entry: dict[str, Any] = {
                "name": str(item.get("name", "")),
                "pct": float(item.get("pct", 0.0)),
            }
            if item.get("count") is not None:
                entry["count"] = int(item["count"])
            if item.get("amount") is not None:
                entry["amount"] = float(item["amount"])
            out.append(entry)
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            entry = {"name": str(item[0]), "pct": float(item[1])}
            if len(item) >= 3:
                third = item[2]
                if isinstance(third, (int,)) or (isinstance(third, float) and third == int(third)):
                    entry["count"] = int(third)
                else:
                    entry["amount"] = float(third)
            out.append(entry)
    return out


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


def _block_filtered_df(raw: pd.DataFrame, block: BlockFilterParams, *, mode: str) -> pd.DataFrame:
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


def _serialize_funnel_cards(cards: list[dict[str, object]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for card in cards:
        item: dict[str, Any] = {
            "stage": str(card.get("stage", "")),
            "count": int(card.get("count", 0)),
            "pctOfPool": float(card.get("pct_of_pool", 0.0)),
            "amountInStage": float(card.get("amount_in_stage", 0.0)),
            "pctAmountOfPool": float(card.get("pct_amount_of_pool", 0.0)),
            "owners": _serialize_owners(list(card.get("owners") or [])),
            "ownersAmount": _serialize_owners(list(card.get("owners_amount") or [])),
        }
        if "sync_delta" in card:
            item["syncDelta"] = int(card.get("sync_delta") or 0)
        result.append(item)
    return result


def _attach_closed_sync_deltas(
    cards: list[dict[str, object]],
    *,
    closed_won: int,
    closed_lost: int,
) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for card in cards:
        c = dict(card)
        stage = str(c.get("stage", "")).casefold()
        if "won" in stage or "ganado" in stage:
            c["sync_delta"] = int(closed_won)
        elif "lost" in stage or "perdido" in stage:
            c["sync_delta"] = int(closed_lost)
        out.append(c)
    return out


def _build_block_summary(raw: pd.DataFrame, block: BlockFilterParams, *, mode: str) -> dict[str, Any]:
    filtered = _block_filtered_df(raw, block, mode=mode)
    open_part, closed_part = split_open_closed(filtered)

    if mode == "open":
        pool = prepare_open_funnel_pool(open_part)
        funnel_cards = build_funnel_stage_cards(pool)
        ranking = build_sales_ranking_by_owner(open_part)
        sync_stats = build_prospecting_sync_stats()
        to_bucket = {int(k): int(v) for k, v in (sync_stats.get("toBucket") or {}).items()}
        # Prospecting open (50/75/90): created_time. Won/Lost: closing date.
        open_cal = apply_calendar_filters(
            raw,
            year=block.year,
            month=block.month,
            day=block.day,
            stages=None,
        )
        open_for_prob, _ = split_open_closed(open_cal)
        prospecting_cards = build_prospecting_probability_cards(
            open_for_prob,
            sync_deltas=to_bucket,
        )
        closed_pool = closed_won_lost_in_calendar(
            raw,
            year=block.year,
            month=block.month,
            day=block.day,
        )
        won_lost_cards = build_closed_won_lost_cards(closed_pool)
        won_lost_cards = _attach_closed_sync_deltas(
            won_lost_cards,
            closed_won=int(sync_stats.get("closedWon") or 0),
            closed_lost=int(sync_stats.get("closedLost") or 0),
        )
        prospecting_cards = list(prospecting_cards) + list(won_lost_cards)
        # Won vs Invoiced: same close-date calendar as Won cards.
        won_vs_invoiced = build_won_vs_invoiced_rows(
            closed_pool,
            year=block.year,
            month=block.month,
            day=block.day,
        )
        return {
            "openFunnelCards": _serialize_funnel_cards(funnel_cards),
            "openRanking": _serialize_ranking(ranking),
            "openDealCount": int(len(open_part)),
            "openFunnelDealCount": int(len(pool)),
            "prospectingCards": _serialize_funnel_cards(prospecting_cards),
            "prospectingSyncSince": sync_stats.get("since"),
            "wonVsInvoiced": won_vs_invoiced,
        }

    # Closed block: ranking / counts by closing date (aligned with Won cards).
    closed_pool = closed_won_lost_in_calendar(
        raw,
        year=block.year,
        month=block.month,
        day=block.day,
    )
    ranking = build_sales_ranking_by_owner(closed_pool)
    return {
        "closedRanking": _serialize_ranking(ranking),
        "closedDealCount": int(len(closed_pool)),
        "closedPoolDealCount": int(len(closed_pool)),
        "closedPoolWarning": False,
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
                "summaryDeals": {"dealCount": 0, "totalAmount": 0.0, "avgWonDays": None},
                "wonVsInvoiced": [],
                "pipelineByCommercial": {
                    "rows": [],
                    "totals": {
                        "openDeals": 0,
                        "openAmount": 0.0,
                        "wonDeals": 0,
                        "wonAmount": 0.0,
                        "lostDeals": 0,
                        "lostAmount": 0.0,
                        "totalDeals": 0,
                        "totalAmount": 0.0,
                        "conversionPct": 0.0,
                        "dealsConversionPct": 0.0,
                        "avgDaysWon": None,
                        "closedDeals": 0,
                        "closedAmount": 0.0,
                        "pipelineAmount": 0.0,
                    },
                },
                "commercialActivity": build_commercial_activity(params.open_block),
            }

        open_summary = _build_block_summary(raw, params.open_block, mode="open")
        closed_summary = _build_block_summary(raw, params.closed_block, mode="closed")
        # Pipeline: open by created_time; won/lost by closing date (same calendar as Prospecting).
        open_filtered = _block_filtered_df(raw, params.open_block, mode="open")
        open_part, _ = split_open_closed(open_filtered)
        closed_pool = closed_won_lost_in_calendar(
            raw,
            year=params.closed_block.year,
            month=params.closed_block.month,
            day=params.closed_block.day,
        )
        won_only = (
            closed_pool.loc[closed_pool["_bucket"] == "Cerrado ganado"].copy()
            if not closed_pool.empty and "_bucket" in closed_pool.columns
            else closed_pool.iloc[0:0].copy()
        )
        lost_only = (
            closed_pool.loc[closed_pool["_bucket"] == "Cerrado perdido"].copy()
            if not closed_pool.empty and "_bucket" in closed_pool.columns
            else closed_pool.iloc[0:0].copy()
        )
        pipeline = build_pipeline_by_owner(open_part, won_only, lost_only)
        # SUMMARY DEALS: created_time calendar (open + closed created in period).
        summary_pool = apply_calendar_filters(
            raw,
            year=params.open_block.year,
            month=params.open_block.month,
            day=params.open_block.day,
            stages=None,
        )
        return {
            "empty": False,
            "summaryDeals": build_summary_deals_cards(summary_pool),
            "pipelineByCommercial": pipeline,
            "commercialActivity": build_commercial_activity(params.open_block),
            **open_summary,
            **closed_summary,
        }

    return with_commercial_cache(
        section="summary",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
    )
