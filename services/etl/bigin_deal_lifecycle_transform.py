"""Refresco de ``bigin_deal_lifecycle`` (duración por probabilidad + total a cierre)."""

from __future__ import annotations

import math
import unicodedata
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.commercial_kpi_matrix import PROSPECTING_PROBABILITY_BUCKETS, probability_as_percent_series


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _to_utc(val: Any) -> pd.Timestamp:
    ts = pd.to_datetime(val, utc=True, errors="coerce")
    return ts


def _bucket(pct: Any) -> int | None:
    s = probability_as_percent_series(pd.Series([pct]))
    if s.empty or pd.isna(s.iloc[0]):
        return None
    p = float(s.iloc[0])
    for b in PROSPECTING_PROBABILITY_BUCKETS:
        if abs(p - b) < 0.51:
            return b
    return None


def _sql_scalar(val: Any) -> Any:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    return val


def _is_won(stage: Any) -> bool:
    s = _fold(str(stage or "").strip().casefold())
    return s in {"cerrado ganado", "closed won"}


def _is_lost(stage: Any) -> bool:
    s = _fold(str(stage or "").strip().casefold())
    return s in {"cerrado perdido", "closed lost"}


def _durations_for_deal(
    hist: pd.DataFrame,
    *,
    created: pd.Timestamp,
    closed: pd.Timestamp | None,
    current_pct: Any,
    now: pd.Timestamp,
) -> tuple[float, float, float, float | None]:
    """days_at_50, days_at_75, days_at_90, days_created_to_close."""
    days = {50: 0.0, 75: 0.0, 90: 0.0}
    end = closed if closed is not None and not pd.isna(closed) else now

    events: list[tuple[pd.Timestamp, int | None]] = []
    if not hist.empty:
        h = hist.sort_values("recorded_at")
        for _, r in h.iterrows():
            ts = _to_utc(r.get("recorded_at"))
            if pd.isna(ts):
                continue
            events.append((ts, _bucket(r.get("probability_pct"))))

    if not events:
        b = _bucket(current_pct)
        if b is not None and not pd.isna(created):
            days[b] = max(0.0, (end - created).total_seconds() / 86400.0)
    else:
        # Prefijo: desde created hasta primer evento con bucket inicial (prev o current).
        cursor_ts = created if not pd.isna(created) else events[0][0]
        cursor_b = events[0][1]
        # Si el primer evento es change, previous bucket no está en esta fila; usar first bucket.
        for ts, b in events:
            if cursor_b is not None and not pd.isna(cursor_ts) and ts > cursor_ts:
                days[cursor_b] = days.get(cursor_b, 0.0) + (ts - cursor_ts).total_seconds() / 86400.0
            cursor_ts = ts
            if b is not None:
                cursor_b = b
        if cursor_b is not None and not pd.isna(cursor_ts) and end > cursor_ts:
            days[cursor_b] = days.get(cursor_b, 0.0) + (end - cursor_ts).total_seconds() / 86400.0

    total = None
    if not pd.isna(created) and closed is not None and not pd.isna(closed):
        raw_total = (closed - created).total_seconds() / 86400.0
        if raw_total >= 0:
            total = round(raw_total, 6)
    return (
        round(days.get(50, 0.0), 6),
        round(days.get(75, 0.0), 6),
        round(days.get(90, 0.0), 6),
        total,
    )


def refresh_bigin_deal_lifecycle(engine: Engine) -> int:
    """TRUNCATE + rebuild ``bigin_deal_lifecycle`` desde deals + probability history."""
    deal_sql = """
        SELECT zoho_id, deal_name, owner_name, account_name, stage, amount,
               probability, created_time, stage_modified_time, closing_date
        FROM bigin_deal
    """
    hist_sql = """
        SELECT zoho_id, probability_pct, previous_probability_pct, event_type, recorded_at
        FROM bigin_deal_probability_history
        ORDER BY zoho_id, recorded_at
    """
    with engine.connect() as conn:
        deals = pd.read_sql(text(deal_sql), conn)
        try:
            hist = pd.read_sql(text(hist_sql), conn)
        except Exception:
            hist = pd.DataFrame(
                columns=[
                    "zoho_id",
                    "probability_pct",
                    "previous_probability_pct",
                    "event_type",
                    "recorded_at",
                ]
            )

    insert_sql = text(
        """
        INSERT INTO bigin_deal_lifecycle (
            zoho_id, deal_name, owner_name, account_name, stage, amount,
            current_probability_pct, created_time, closed_time,
            is_closed_won, is_closed_lost,
            days_at_50, days_at_75, days_at_90, days_created_to_close,
            last_event_at, db_refreshed_at
        ) VALUES (
            :zoho_id, :deal_name, :owner_name, :account_name, :stage, :amount,
            :current_probability_pct, :created_time, :closed_time,
            :is_closed_won, :is_closed_lost,
            :days_at_50, :days_at_75, :days_at_90, :days_created_to_close,
            :last_event_at, now()
        )
        """
    )

    now = pd.Timestamp.now(tz="UTC")
    n = 0
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE bigin_deal_lifecycle"))
        if deals.empty:
            return 0
        for _, deal in deals.iterrows():
            zid = str(deal["zoho_id"])
            created = _to_utc(deal.get("created_time"))
            won = _is_won(deal.get("stage"))
            lost = _is_lost(deal.get("stage"))
            closed = pd.NaT
            if won or lost:
                closed = _to_utc(deal.get("stage_modified_time"))
                if pd.isna(closed):
                    # Bigin often leaves Stage_Modified_Time empty; Closing_Date is date-only.
                    cd = deal.get("closing_date")
                    if cd is not None and not (isinstance(cd, float) and math.isnan(cd)):
                        closed = pd.to_datetime(cd, utc=True, errors="coerce")
                        if not pd.isna(closed):
                            closed = closed.normalize()
            sub = (
                hist.loc[hist["zoho_id"].astype(str) == zid]
                if not hist.empty and "zoho_id" in hist.columns
                else hist.iloc[0:0]
            )
            d50, d75, d90, d_total = _durations_for_deal(
                sub,
                created=created,
                closed=None if pd.isna(closed) else closed,
                current_pct=deal.get("probability"),
                now=now,
            )
            last_event = None
            if not sub.empty and "recorded_at" in sub.columns:
                last_event = _to_utc(sub["recorded_at"].max())
                if pd.isna(last_event):
                    last_event = None
            pct_series = probability_as_percent_series(pd.Series([deal.get("probability")]))
            cur_pct = None if pct_series.empty or pd.isna(pct_series.iloc[0]) else float(pct_series.iloc[0])
            conn.execute(
                insert_sql,
                {
                    "zoho_id": zid,
                    "deal_name": _sql_scalar(deal.get("deal_name")),
                    "owner_name": _sql_scalar(deal.get("owner_name")),
                    "account_name": _sql_scalar(deal.get("account_name")),
                    "stage": _sql_scalar(deal.get("stage")),
                    "amount": _sql_scalar(deal.get("amount")),
                    "current_probability_pct": cur_pct,
                    "created_time": _sql_scalar(created),
                    "closed_time": _sql_scalar(closed),
                    "is_closed_won": won,
                    "is_closed_lost": lost,
                    "days_at_50": d50,
                    "days_at_75": d75,
                    "days_at_90": d90,
                    "days_created_to_close": d_total,
                    "last_event_at": _sql_scalar(last_event),
                },
            )
            n += 1
    return n
