"""Load bigin_deal_analytics with TTL cache and optional SQL date bounds."""

from __future__ import annotations

import calendar
import logging
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError

from api.app.services.commercial.common import BlockFilterParams
from api.app.services.kpi.data_cache import get_cached_analytics, invalidate_analytics_cache
from services.commercial_kpi_matrix import load_analytics_minimal_sql
from services.database import engine
from services.etl.sync_run_log import PIPELINE_BIGIN_DEALS
from services.secrets_env import get_database_url

logger = logging.getLogger("qct.commercial.data")

DATASET_KEY = "commercial"


def get_commercial_refresh_token() -> str:
    url = get_database_url()
    if not url:
        return "no-db"
    try:
        eng = create_engine(url, pool_pre_ping=True)
        with eng.connect() as conn:
            deals = conn.execute(
                text(
                    "SELECT COUNT(*)::text || '-' || COALESCE(MAX(modified_time)::text, '') "
                    "FROM bigin_deal_analytics"
                )
            ).scalar()
            try:
                acts = conn.execute(
                    text(
                        "SELECT COUNT(*)::text || '-' || COALESCE(MAX(db_updated_at)::text, '') "
                        "FROM bigin_activity"
                    )
                ).scalar()
            except Exception:
                acts = "no-activity"
            return f"{deals}|{acts}"
    except Exception:
        logger.exception("Failed to read commercial refresh token")
        return "error"


def invalidate_commercial_data_cache() -> None:
    invalidate_analytics_cache(DATASET_KEY)


def get_commercial_last_sync() -> dict[str, Any] | None:
    """Latest Bigin deals ETL run from ``etl_sync_run`` (date/time for the UI)."""
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT finished_at, rows_upserted, status
                    FROM etl_sync_run
                    WHERE pipeline = :pipeline
                    ORDER BY finished_at DESC NULLS LAST
                    LIMIT 1
                    """
                ),
                {"pipeline": PIPELINE_BIGIN_DEALS},
            ).mappings().first()
    except Exception:
        logger.exception("Failed to read commercial last sync")
        return None
    if row is None:
        return None
    finished = row["finished_at"]
    if finished is None:
        finished_iso = None
    else:
        if getattr(finished, "tzinfo", None) is None:
            finished = finished.replace(tzinfo=timezone.utc)
        finished_iso = finished.isoformat()
    return {
        "finishedAt": finished_iso,
        "rowsUpserted": int(row["rows_upserted"] or 0),
        "status": str(row["status"] or ""),
    }


def _block_date_bounds(block: BlockFilterParams) -> tuple[datetime | None, datetime | None]:
    """Return UTC [start, end) bounds when year/month/day narrow the range."""
    if block.year == "Todos":
        return None, None
    year = int(block.year)
    month_num = 1
    day_start = 1
    day_end = 31
    if block.month != "Todos":
        month_num = list(calendar.month_name).index(block.month)
        day_end = calendar.monthrange(year, month_num)[1]
    if block.day != "Todos":
        day_start = int(block.day)
        day_end = day_start
    start = datetime(year, month_num, day_start, tzinfo=timezone.utc)
    if block.day != "Todos":
        end = datetime(year, month_num, day_end, 23, 59, 59, tzinfo=timezone.utc)
    elif block.month != "Todos":
        end_day = calendar.monthrange(year, month_num)[1]
        end = datetime(year, month_num, end_day, 23, 59, 59, tzinfo=timezone.utc)
    else:
        end = datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
    return start, end


def _read_analytics_table(eng: Any, *, include_optional: bool, where_sql: str, params: dict) -> pd.DataFrame:
    def _query(conn: Any, *, include_opt: bool) -> pd.DataFrame:
        conn.execute(text("SET statement_timeout = '90s'"))
        base = load_analytics_minimal_sql(include_optional=include_opt)
        sql = f"{base} {where_sql}" if where_sql else base
        df = pd.read_sql(text(sql), conn, params=params)
        conn.commit()
        return df

    try:
        with eng.connect() as conn:
            return _query(conn, include_opt=include_optional)
    except ProgrammingError as exc:
        err = str(exc).lower()
        if "account_name" in err or "probability" in err or "does not exist" in err:
            with eng.connect() as conn:
                return _query(conn, include_opt=False)
        raise


def _load_full_analytics() -> pd.DataFrame:
    url = get_database_url()
    if not url:
        return pd.DataFrame()
    eng = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=2,
        max_overflow=2,
        pool_reset_on_return="rollback",
        connect_args={"connect_timeout": 15},
    )
    return _read_analytics_table(eng, include_optional=True, where_sql="", params={})


def load_commercial_analytics(
    open_block: BlockFilterParams | None = None,
    closed_block: BlockFilterParams | None = None,
) -> pd.DataFrame:
    """Load analytics; uses SQL bounds when both blocks share identical narrow filters."""
    url = get_database_url()
    if not url:
        return pd.DataFrame()

    bounds_list = []
    for block in (open_block, closed_block):
        if block is not None:
            bounds_list.append(_block_date_bounds(block))

    use_sql_filter = False
    where_sql = ""
    params: dict[str, Any] = {}
    if bounds_list and all(b[0] is not None for b in bounds_list):
        starts = [b[0] for b in bounds_list if b[0] is not None]
        ends = [b[1] for b in bounds_list if b[1] is not None]
        if starts and ends:
            start = min(starts)
            end = max(ends)
            where_sql = (
                "WHERE ("
                "(created_time >= :start AND created_time <= :end)"
                " OR (closing_date >= :start AND closing_date <= :end)"
                " OR (stage_modified_time >= :start AND stage_modified_time <= :end)"
                ")"
            )
            params = {"start": start, "end": end}
            use_sql_filter = True

    if use_sql_filter:
        eng = create_engine(
            url,
            pool_pre_ping=True,
            pool_recycle=300,
            pool_size=2,
            max_overflow=2,
            pool_reset_on_return="rollback",
            connect_args={"connect_timeout": 15},
        )
        try:
            return _read_analytics_table(eng, include_optional=True, where_sql=where_sql, params=params)
        except (DBAPIError, OperationalError) as exc:
            logger.warning("SQL-filtered commercial load failed, falling back to cache: %s", exc)

    return get_cached_analytics(
        DATASET_KEY,
        loader=_load_full_analytics,
        refresh_token_fn=get_commercial_refresh_token,
    )


def build_commercial_data_status() -> dict[str, Any]:
    url = get_database_url()
    if not url:
        return {"databaseConfigured": False, "rowCount": 0, "message": "DATABASE_URL not configured"}
    try:
        df = load_commercial_analytics()
        return {
            "databaseConfigured": True,
            "rowCount": int(len(df)),
            "message": "OK" if not df.empty else "Table empty — run sync_bigin_deals ETL",
        }
    except Exception as exc:
        return {
            "databaseConfigured": True,
            "rowCount": 0,
            "message": str(exc),
        }
