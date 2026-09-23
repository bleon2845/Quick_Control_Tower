"""Deals Commercial al 90% (open) mapeados a BL de Budget Compliance."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.commercial_kpi_matrix import _bucket_probability_pct, split_open_closed
from services.database import engine
from services.finance_bl_lines import (
    BL_DEDICATED,
    BL_DRAYAGE,
    BL_FTL,
    BL_LTL,
    BL_TRANSFER,
    BL_WH_QUICK,
    INCOME_ROWS,
)

COMMERCIAL_BL_TO_FINANCE: dict[str, str] = {
    "LOCAL": BL_TRANSFER,
    "DEDICATED": BL_DEDICATED,
    "DRAYAGE": BL_DRAYAGE,
    "LTL": BL_LTL,
    "FTL": BL_FTL,
    "WAREHOUSE": BL_WH_QUICK,
    "FULFILLMENT": BL_WH_QUICK,
}


def map_commercial_bl_to_finance(value: object) -> str | None:
    key = str(value or "").strip().upper()
    if not key:
        return None
    return COMMERCIAL_BL_TO_FINANCE.get(key)


def _month_bounds_utc(year: int, month: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    start = pd.Timestamp(year=int(year), month=int(month), day=1, tz="UTC")
    if int(month) == 12:
        end = pd.Timestamp(year=int(year) + 1, month=1, day=1, tz="UTC")
    else:
        end = pd.Timestamp(year=int(year), month=int(month) + 1, day=1, tz="UTC")
    return start, end


def _empty_amounts() -> dict[str, float]:
    return {bl: 0.0 for bl in INCOME_ROWS}


def prospecting_90_amounts_from_deals(
    deals_df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> dict[str, float]:
    """Suma amount de deals abiertos bucket 90% creados en el mes (UTC), por BL Finances."""
    amounts = _empty_amounts()
    if deals_df is None or deals_df.empty:
        return amounts
    if "created_time" not in deals_df.columns:
        return amounts

    working = deals_df.copy()
    created = pd.to_datetime(working["created_time"], utc=True, errors="coerce")
    start, end = _month_bounds_utc(year, month)
    working = working.loc[created.notna() & (created >= start) & (created < end)].copy()
    if working.empty:
        return amounts

    open_part, _closed = split_open_closed(working)
    if open_part.empty:
        return amounts

    open_part = open_part.copy()
    open_part["_prob_bucket"] = open_part.get(
        "probability", pd.Series(index=open_part.index)
    ).map(_bucket_probability_pct)
    open_part = open_part.loc[open_part["_prob_bucket"] == 90].copy()
    if open_part.empty:
        return amounts

    open_part["_finance_bl"] = open_part.get(
        "business_line_normalized", pd.Series(index=open_part.index)
    ).map(map_commercial_bl_to_finance)
    open_part["amount"] = pd.to_numeric(open_part.get("amount"), errors="coerce").fillna(0)
    open_part = open_part.loc[open_part["_finance_bl"].notna() & (open_part["amount"] != 0)]
    if open_part.empty:
        return amounts

    grouped = open_part.groupby("_finance_bl", dropna=False)["amount"].sum()
    for bl, value in grouped.items():
        key = str(bl)
        if key in amounts:
            amounts[key] = float(value)
    return amounts


def _load_deals_created_in_month(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    db = eng or engine
    start, end = _month_bounds_utc(year, month)
    sql = text(
        """
        SELECT
            business_line_normalized,
            amount,
            probability,
            stage,
            created_time
        FROM bigin_deal_analytics
        WHERE created_time >= :start_at
          AND created_time < :end_at
        """
    )
    with db.connect() as conn:
        rows = conn.execute(
            sql,
            {"start_at": start.to_pydatetime(), "end_at": end.to_pydatetime()},
        ).mappings().all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(row) for row in rows])


def prospecting_90_amounts_by_finance_bl(
    year: int,
    month: int,
    *,
    deals_df: pd.DataFrame | None = None,
    eng: Engine | None = None,
) -> dict[str, float]:
    if deals_df is None:
        try:
            deals_df = _load_deals_created_in_month(year, month, eng=eng)
        except Exception:
            return _empty_amounts()
    return prospecting_90_amounts_from_deals(deals_df, year=year, month=month)
