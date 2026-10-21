"""Deals Commercial al 90% (open) mapeados a BL de Budget Compliance."""

from __future__ import annotations

from calendar import monthrange
from datetime import date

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


def _empty_amounts() -> dict[str, float]:
    return {bl: 0.0 for bl in INCOME_ROWS}


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    last_day = monthrange(int(year), int(month))[1]
    return date(int(year), int(month), 1), date(int(year), int(month), last_day)


def _closing_in_month(series: pd.Series, *, year: int, month: int) -> pd.Series:
    closing = pd.to_datetime(series, errors="coerce")
    if closing.empty:
        return pd.Series(False, index=series.index)
    tz = getattr(closing.dt, "tz", None)
    if tz is not None:
        closing = closing.dt.tz_convert("UTC")
    return (closing.dt.year == int(year)) & (closing.dt.month == int(month))


def prospecting_90_amounts_from_deals(
    deals_df: pd.DataFrame,
    *,
    year: int | None = None,
    month: int | None = None,
) -> dict[str, float]:
    """
    Suma amount de deals abiertos bucket 90% cuya ``closing_date`` cae en el
    mes de Analysis (año/mes de Budget Compliance).
    """
    amounts = _empty_amounts()
    if deals_df is None or deals_df.empty or year is None or month is None:
        return amounts

    open_part, _closed = split_open_closed(deals_df)
    if open_part.empty:
        return amounts

    open_part = open_part.copy()
    if "closing_date" not in open_part.columns:
        return amounts
    open_part = open_part.loc[
        _closing_in_month(open_part["closing_date"], year=year, month=month)
    ].copy()
    if open_part.empty:
        return amounts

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


def _load_open_pipeline_deals(
    *,
    year: int | None = None,
    month: int | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    db = eng or engine
    params: dict[str, object] = {}
    month_filter = ""
    if year is not None and month is not None:
        start, end = _month_bounds(year, month)
        month_filter = "WHERE closing_date >= :start AND closing_date <= :end"
        params = {"start": start, "end": end}
    sql = text(
        f"""
        SELECT
            business_line_normalized,
            amount,
            probability,
            stage,
            created_time,
            closing_date
        FROM bigin_deal_analytics
        {month_filter}
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(row) for row in rows])


def prospecting_90_amounts_by_finance_bl(
    year: int | None = None,
    month: int | None = None,
    *,
    deals_df: pd.DataFrame | None = None,
    eng: Engine | None = None,
) -> dict[str, float]:
    if deals_df is None:
        try:
            deals_df = _load_open_pipeline_deals(year=year, month=month, eng=eng)
        except Exception:
            return _empty_amounts()
    return prospecting_90_amounts_from_deals(deals_df, year=year, month=month)
