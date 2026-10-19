"""Commercial Activity KPIs from ``public.bigin_activity`` (ETL sync_bigin_activities)."""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd
from sqlalchemy import text

from api.app.services.commercial.common import BlockFilterParams
from api.app.services.commercial.data_service import _block_date_bounds
from services.commercial_kpi_matrix import apply_calendar_filters
from services.database import engine

logger = logging.getLogger("qct.commercial.activity")

STALE_DAYS = 14
STALE_TABLE_LIMIT = 80


def _empty_activity_payload() -> dict[str, Any]:
    return {
        "cards": {
            "activityVolume": 0,
            "accountsTouched": 0,
            "openFollowUps": 0,
            "staleAccounts": 0,
            "emailCount": 0,
            "callCount": 0,
            "eventCount": 0,
            "otherCount": 0,
        },
        "byOwner": [],
        "staleAccounts": [],
        "staleDays": STALE_DAYS,
    }


def load_activities_frame(block: BlockFilterParams) -> pd.DataFrame:
    """Load activity rows; optional SQL bounds from open-block calendar, then exact filter."""
    start, end = _block_date_bounds(block)
    where_parts: list[str] = []
    params: dict[str, Any] = {}
    if start is not None and end is not None:
        # Wider pull for stale (need history); still bound when year selected.
        where_parts.append("created_time >= :start_dt AND created_time <= :end_dt")
        params["start_dt"] = start
        params["end_dt"] = end

    # For stale accounts we need recent history beyond the open filter window when year=Todos
    # or when month is narrow — load a second unbounded query only for stale.
    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

    sql = f"""
        SELECT
            activity_module,
            zoho_id,
            subject,
            status,
            owner_name,
            priority,
            created_time,
            modified_time,
            related_module,
            related_to,
            call_type
        FROM public.bigin_activity
        {where_sql}
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SET statement_timeout = '60s'"))
            df = pd.read_sql(text(sql), conn, params=params)
            conn.commit()
    except Exception:
        logger.exception("Failed to load bigin_activity")
        return pd.DataFrame()

    if df.empty:
        return df

    df["created_time"] = pd.to_datetime(df["created_time"], utc=True, errors="coerce")
    df["owner_name"] = df["owner_name"].fillna("(sin owner)").astype(str).str.strip()
    df["subject"] = df["subject"].fillna("").astype(str)
    df["status"] = df["status"].fillna("").astype(str)
    df["related_module"] = df["related_module"].fillna("").astype(str)
    df["related_to"] = df["related_to"].fillna("").astype(str).str.strip()
    df["activity_module"] = df["activity_module"].fillna("").astype(str)
    return df


def load_activities_for_stale() -> pd.DataFrame:
    """All account-linked activities (for last-touch / stale), independent of open filter."""
    sql = """
        SELECT
            activity_module,
            owner_name,
            subject,
            status,
            created_time,
            related_module,
            related_to
        FROM public.bigin_activity
        WHERE related_module = 'Accounts'
          AND related_to IS NOT NULL
          AND BTRIM(related_to) <> ''
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SET statement_timeout = '60s'"))
            df = pd.read_sql(text(sql), conn)
            conn.commit()
    except Exception:
        logger.exception("Failed to load stale-scope activities")
        return pd.DataFrame()

    if df.empty:
        return df
    df["created_time"] = pd.to_datetime(df["created_time"], utc=True, errors="coerce")
    df["owner_name"] = df["owner_name"].fillna("(sin owner)").astype(str).str.strip()
    df["related_to"] = df["related_to"].fillna("").astype(str).str.strip()
    df["status"] = df["status"].fillna("").astype(str)
    df["subject"] = df["subject"].fillna("").astype(str)
    df["activity_module"] = df["activity_module"].fillna("").astype(str)
    return df


def _classify_outreach(row: pd.Series) -> str:
    mod = str(row.get("activity_module") or "").casefold()
    subj = str(row.get("subject") or "").casefold()
    if mod == "calls" or "llamada" in subj:
        return "call"
    if mod == "events":
        return "event"
    if "email" in subj:
        return "email"
    return "other"


def _is_open_followup(row: pd.Series) -> bool:
    if str(row.get("activity_module") or "").casefold() != "tasks":
        return False
    st = str(row.get("status") or "").casefold()
    return st in {"en curso", "not started", "in progress", "pendiente"}


def build_commercial_activity(block: BlockFilterParams) -> dict[str, Any]:
    """KPIs for the Commercial Activity section (Open Operation calendar)."""
    raw = load_activities_frame(block)
    if raw.empty:
        period = pd.DataFrame(
            columns=[
                "activity_module",
                "owner_name",
                "related_module",
                "related_to",
                "_outreach",
                "_open_fu",
            ]
        )
    else:
        period = apply_calendar_filters(
            raw,
            year=block.year,
            month=block.month,
            day=block.day,
            stages=None,
        )
        if period.empty:
            period = pd.DataFrame(
                columns=[
                    "activity_module",
                    "owner_name",
                    "related_module",
                    "related_to",
                    "_outreach",
                    "_open_fu",
                ]
            )
        else:
            period = period.copy()
            period["_outreach"] = period.apply(_classify_outreach, axis=1)
            period["_open_fu"] = period.apply(_is_open_followup, axis=1)

    email_n = int((period["_outreach"] == "email").sum()) if not period.empty else 0
    call_n = int((period["_outreach"] == "call").sum()) if not period.empty else 0
    event_n = int((period["_outreach"] == "event").sum()) if not period.empty else 0
    other_n = int((period["_outreach"] == "other").sum()) if not period.empty else 0
    open_fu = int(period["_open_fu"].sum()) if not period.empty else 0

    accounts_touched = 0
    if not period.empty:
        acct_mask = (period["related_module"].str.casefold() == "accounts") & (
            period["related_to"].str.len() > 0
        )
        accounts_touched = int(period.loc[acct_mask, "related_to"].nunique())

    by_owner = _build_owner_rows(period)
    stale_rows, stale_count = _build_stale_accounts()

    return {
        "cards": {
            "activityVolume": int(len(period)),
            "accountsTouched": accounts_touched,
            "openFollowUps": open_fu,
            "staleAccounts": stale_count,
            "emailCount": email_n,
            "callCount": call_n,
            "eventCount": event_n,
            "otherCount": other_n,
        },
        "byOwner": by_owner,
        "staleAccounts": stale_rows,
        "staleDays": STALE_DAYS,
    }


def _build_owner_rows(period: pd.DataFrame) -> list[dict[str, Any]]:
    if period.empty:
        return []
    rows: list[dict[str, Any]] = []
    for owner, g in period.groupby("owner_name", dropna=False):
        acct_mask = (g["related_module"].str.casefold() == "accounts") & (g["related_to"].str.len() > 0)
        accounts = int(g.loc[acct_mask, "related_to"].nunique())
        emails = int((g["_outreach"] == "email").sum())
        calls = int((g["_outreach"] == "call").sum())
        events = int((g["_outreach"] == "event").sum())
        open_fu = int(g["_open_fu"].sum())
        rows.append(
            {
                "ownerName": str(owner),
                "activityCount": int(len(g)),
                "accountsTouched": accounts,
                "emailCount": emails,
                "callCount": calls,
                "eventCount": events,
                "openFollowUps": open_fu,
            }
        )
    rows.sort(key=lambda r: (-r["activityCount"], r["ownerName"].casefold()))
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    return rows


def _build_stale_accounts() -> tuple[list[dict[str, Any]], int]:
    src = load_activities_for_stale()
    if src.empty:
        return [], 0

    now = pd.Timestamp.now(tz="UTC")
    src["_open_fu"] = src.apply(_is_open_followup, axis=1)

    grouped = (
        src.groupby("related_to", dropna=False)
        .agg(
            lastActivity=("created_time", "max"),
            activityCount=("created_time", "count"),
            openFollowUps=("_open_fu", "sum"),
        )
        .reset_index()
        .rename(columns={"related_to": "accountName"})
    )

    # Owner of the most recent activity per account
    src_sorted = src.sort_values("created_time", ascending=False)
    last_owner = src_sorted.groupby("related_to", as_index=False).first()[["related_to", "owner_name"]]
    last_owner = last_owner.rename(columns={"related_to": "accountName", "owner_name": "ownerName"})
    grouped = grouped.merge(last_owner, on="accountName", how="left")

    grouped["lastActivity"] = pd.to_datetime(grouped["lastActivity"], utc=True, errors="coerce")
    grouped["daysSinceLast"] = (now - grouped["lastActivity"]).dt.days
    stale = grouped[grouped["daysSinceLast"].fillna(STALE_DAYS + 1) >= STALE_DAYS].copy()
    stale = stale.sort_values(["daysSinceLast", "activityCount"], ascending=[False, False])
    total = int(len(stale))
    out: list[dict[str, Any]] = []
    for _, row in stale.head(STALE_TABLE_LIMIT).iterrows():
        last = row["lastActivity"]
        out.append(
            {
                "accountName": str(row["accountName"]),
                "ownerName": str(row.get("ownerName") or "(sin owner)"),
                "lastActivity": last.isoformat() if pd.notna(last) else None,
                "daysSinceLast": int(row["daysSinceLast"]) if pd.notna(row["daysSinceLast"]) else None,
                "activityCount": int(row["activityCount"]),
                "openFollowUps": int(row["openFollowUps"]),
            }
        )
    return out, total
