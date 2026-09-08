"""Business Prospecting: sync deltas from probability history + closed transitions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import text

from services.commercial_kpi_matrix import PROSPECTING_PROBABILITY_BUCKETS
from services.database import engine
from services.etl.sync_run_log import PIPELINE_BIGIN_DEALS


def _last_successful_sync_before_now() -> datetime | None:
    """Inicio de ventana: sync Bigin deals exitoso anterior (OFFSET 1)."""
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT started_at
                    FROM etl_sync_run
                    WHERE pipeline = :p AND status = 'success'
                    ORDER BY started_at DESC
                    LIMIT 1 OFFSET 1
                    """
                ),
                {"p": PIPELINE_BIGIN_DEALS},
            ).fetchone()
            if row and row[0] is not None:
                ts = row[0]
                if getattr(ts, "tzinfo", None) is None:
                    return ts.replace(tzinfo=timezone.utc)
                return ts
            # Primer sync con historial: contar todo desde epoch.
            return datetime(1970, 1, 1, tzinfo=timezone.utc)
    except Exception:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)


def load_probability_history_since(since: datetime | None) -> pd.DataFrame:
    cols = [
        "zoho_id",
        "probability_pct",
        "previous_probability_pct",
        "stage",
        "event_type",
        "recorded_at",
    ]
    if since is None:
        return pd.DataFrame(columns=cols)
    try:
        with engine.connect() as conn:
            df = pd.read_sql(
                text(
                    """
                    SELECT zoho_id, probability_pct, previous_probability_pct,
                           stage, event_type, recorded_at
                    FROM bigin_deal_probability_history
                    WHERE recorded_at >= :since
                    ORDER BY recorded_at
                    """
                ),
                conn,
                params={"since": since},
            )
        return df
    except Exception:
        return pd.DataFrame(columns=cols)


def _bucket_from_pct(val: object) -> int | None:
    try:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return None
        p = float(val)
    except (TypeError, ValueError):
        return None
    for b in PROSPECTING_PROBABILITY_BUCKETS:
        if abs(p - b) < 0.51:
            return b
    return None


def compute_sync_transition_stats(hist: pd.DataFrame) -> dict[str, Any]:
    """
    Desde el último sync:
    - nuevos/entradas a 50, 75, 90
    - pasaron a cerrado ganado / perdido
    """
    to_bucket = {b: 0 for b in PROSPECTING_PROBABILITY_BUCKETS}
    closed_won = 0
    closed_lost = 0
    if hist.empty:
        return {
            "toBucket": to_bucket,
            "closedWon": closed_won,
            "closedLost": closed_lost,
            "since": None,
        }

    for _, row in hist.iterrows():
        et = str(row.get("event_type") or "")
        if et == "closed_won":
            closed_won += 1
            continue
        if et == "closed_lost":
            closed_lost += 1
            continue
        if et in {"set", "change"}:
            b = _bucket_from_pct(row.get("probability_pct"))
            if b is not None:
                prev_b = _bucket_from_pct(row.get("previous_probability_pct"))
                # Contar llegada al bucket (nuevo set o change hacia ese %).
                if et == "set" or prev_b != b:
                    to_bucket[b] = to_bucket.get(b, 0) + 1

    return {
        "toBucket": to_bucket,
        "closedWon": closed_won,
        "closedLost": closed_lost,
    }


def build_prospecting_sync_stats() -> dict[str, Any]:
    since = _last_successful_sync_before_now()
    hist = load_probability_history_since(since)
    stats = compute_sync_transition_stats(hist)
    stats["since"] = since.isoformat() if since is not None else None
    return stats
