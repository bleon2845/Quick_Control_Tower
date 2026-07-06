"""
Transformaciones y refresco de `bigin_deal_analytics` desde `bigin_deal` +
`bigin_deal_stage_history`.

Timeline de etapas en JSON; métricas agregadas en columnas fijas para analítica comercial.
"""

from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.bigin_business_line import normalize_business_line_from_deal_name

_EXCLUDED_PAYLOAD_KEYS = frozenset(
    {
        "record_creation_source_id__s",
        "sub_pipeline",
        "pipeline",
        "modified_by",
        "created_by",
        "tag",
    }
)

_MAX_TIMELINE_STEPS = 50


def strip_excluded_from_payload_dict(row_dict: dict[str, Any]) -> dict[str, Any]:
    """Quita claves que no deben persistir en payload ni analítica."""
    return {k: v for k, v in row_dict.items() if str(k).lower() not in _EXCLUDED_PAYLOAD_KEYS}


def _to_utc_ts(val: Any) -> pd.Timestamp:
    if val is None:
        return pd.NaT
    try:
        if isinstance(val, float) and math.isnan(val):
            return pd.NaT
    except (TypeError, ValueError):
        pass
    try:
        if pd.isna(val):
            return pd.NaT
    except (TypeError, ValueError):
        pass
    return pd.to_datetime(val, utc=True, errors="coerce")


def _norm_stage(val: Any) -> str | None:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return str(val)


def _sql_scalar(val: Any) -> Any:
    """Evita enviar NaT/NaN/NA a PostgreSQL (psycopg2 los serializa como texto inválido)."""
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return val


def _timeline_for_zoho(
    zoho_id: str,
    hist: pd.DataFrame,
    deal_row: pd.Series,
) -> tuple[list[dict[str, Any]], list[float | None], bool, float | None, float | None, int]:
    """timeline, gaps, truncated, avg_gap_days, total_span_days, num_intervals."""
    rows: list[tuple[str | None, pd.Timestamp]] = []
    if not hist.empty:
        sub = hist[hist["zoho_id"].astype(str) == zoho_id].copy()
        sub = sub.sort_values(by=["stage_modified_time", "recorded_at"], na_position="last")
        for _, r in sub.iterrows():
            st = _norm_stage(r.get("stage"))
            ts = _to_utc_ts(r.get("stage_modified_time"))
            if st is None and pd.isna(ts):
                continue
            if rows and rows[-1][0] == st and rows[-1][1] == ts:
                continue
            rows.append((st, ts))

    cur_st = _norm_stage(deal_row.get("stage"))
    cur_ts = _to_utc_ts(deal_row.get("stage_modified_time"))
    if rows:
        last_st, last_ts = rows[-1]
        if cur_st != last_st or (not pd.isna(cur_ts) and (pd.isna(last_ts) or cur_ts != last_ts)):
            rows.append((cur_st, cur_ts))
    else:
        rows.append((cur_st, cur_ts))

    truncated = len(rows) > _MAX_TIMELINE_STEPS
    if truncated:
        rows = rows[:_MAX_TIMELINE_STEPS]

    timeline: list[dict[str, Any]] = []
    gaps: list[float | None] = []
    for i, (st, ts) in enumerate(rows):
        iso = None if pd.isna(ts) else ts.isoformat()
        timeline.append({"order": i + 1, "stage": st, "stage_modified_time": iso})
        if i == 0:
            gaps.append(None)
        else:
            prev_ts = rows[i - 1][1]
            if pd.isna(ts) or pd.isna(prev_ts):
                gaps.append(None)
            else:
                gaps.append(round((ts - prev_ts).total_seconds() / 86400.0, 6))

    gap_vals = [g for g in gaps if g is not None]
    avg_gap = round(sum(gap_vals) / len(gap_vals), 6) if gap_vals else None
    first_ts = rows[0][1] if rows else pd.NaT
    last_ts = rows[-1][1] if rows else pd.NaT
    if not pd.isna(first_ts) and not pd.isna(last_ts) and len(rows) > 1:
        total_days = round((last_ts - first_ts).total_seconds() / 86400.0, 6)
    elif not pd.isna(first_ts) and not pd.isna(last_ts) and len(rows) == 1:
        total_days = 0.0
    else:
        total_days = None

    num_intervals = max(0, len(rows) - 1)
    return timeline, gaps, truncated, avg_gap, total_days, num_intervals


def refresh_bigin_deal_analytics(engine: Engine) -> int:
    """Vacía y repuebla `bigin_deal_analytics`. Retorna número de filas insertadas."""
    hist_sql = """
        SELECT zoho_id, stage, stage_modified_time, recorded_at
        FROM bigin_deal_stage_history
        ORDER BY zoho_id, stage_modified_time NULLS LAST, recorded_at
    """
    deal_sql = """
        SELECT zoho_id, owner_name, modified_time, description, created_time, amount,
               stage_modified_time, probability, closing_date, contact_name,
               last_activity_time, deal_name, stage, account_name
        FROM bigin_deal
    """
    with engine.connect() as conn:
        hist = pd.read_sql(text(hist_sql), conn)
        deals = pd.read_sql(text(deal_sql), conn)

    if deals.empty:
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE bigin_deal_analytics"))
        return 0

    insert_sql = text(
        """
        INSERT INTO bigin_deal_analytics (
            zoho_id, deal_name, owner_name, amount, probability, closing_date,
            contact_name, last_activity_time, account_name, description,
            created_time, modified_time, stage, stage_modified_time,
            business_line_normalized,
            stage_timeline_json, days_between_stages_json,
            avg_days_between_stages, total_days_first_to_last_stage,
            num_transitions, timeline_truncated, db_refreshed_at
        ) VALUES (
            :zoho_id, :deal_name, :owner_name, :amount, :probability, :closing_date,
            :contact_name, :last_activity_time, :account_name, :description,
            :created_time, :modified_time, :stage, :stage_modified_time,
            :business_line_normalized,
            CAST(:stage_timeline_json AS jsonb), CAST(:days_between_stages_json AS jsonb),
            :avg_days_between_stages, :total_days_first_to_last_stage,
            :num_transitions, :timeline_truncated, now()
        )
        """
    )

    n = 0
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE bigin_deal_analytics"))
        for _, deal in deals.iterrows():
            zid = str(deal["zoho_id"])
            timeline, gaps, truncated, avg_gap, total_days, n_trans = _timeline_for_zoho(
                zid, hist, deal
            )
            bline = normalize_business_line_from_deal_name(deal.get("deal_name"))
            conn.execute(
                insert_sql,
                {
                    "zoho_id": zid,
                    "deal_name": _sql_scalar(deal.get("deal_name")),
                    "owner_name": _sql_scalar(deal.get("owner_name")),
                    "amount": _sql_scalar(deal.get("amount")),
                    "probability": _sql_scalar(deal.get("probability")),
                    "closing_date": _sql_scalar(deal.get("closing_date")),
                    "contact_name": _sql_scalar(deal.get("contact_name")),
                    "last_activity_time": _sql_scalar(deal.get("last_activity_time")),
                    "account_name": _sql_scalar(deal.get("account_name")),
                    "description": _sql_scalar(deal.get("description")),
                    "created_time": _sql_scalar(deal.get("created_time")),
                    "modified_time": _sql_scalar(deal.get("modified_time")),
                    "stage": _sql_scalar(deal.get("stage")),
                    "stage_modified_time": _sql_scalar(deal.get("stage_modified_time")),
                    "business_line_normalized": bline,
                    "stage_timeline_json": json.dumps(timeline, ensure_ascii=False),
                    "days_between_stages_json": json.dumps(gaps, ensure_ascii=False),
                    "avg_days_between_stages": _sql_scalar(avg_gap),
                    "total_days_first_to_last_stage": _sql_scalar(total_days),
                    "num_transitions": n_trans,
                    "timeline_truncated": truncated,
                },
            )
            n += 1

    return n
