"""
Inbound monthly KPI — two layers (archive + recent).

Archive: closed months; frozen once.
Recent: live months; recalculated each ETL run.

Calendar rules: ``services.kpi_monthly_calendar`` (``ETL_KPI_MONTHLY_BOUNDARY_DAY``, default 5).

Aggregates from ``mintsoft_asn_analytics``:
- Quantities use ``quantity_booked`` as received (matches dashboard KPI cards).
- Order counts use ``asn_id`` (matches ``calculate_poreference_on_time_summary``).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import get_engine
from services.kpi_monthly_calendar import (
    archive_cutoff_exclusive,
    months_to_freeze,
    months_to_refresh_recent,
)

logger = logging.getLogger("qct.inbound.monthly_layers")

TABLE_KPI_ARCHIVE = "inbound_monthly_kpi_archive"
TABLE_KPI_RECENT = "inbound_monthly_kpi_recent"
TABLE_ONTIME_ARCHIVE = "inbound_monthly_ontime_archive"
TABLE_ONTIME_RECENT = "inbound_monthly_ontime_recent"

_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE = """
      AND client_shortname IS NOT NULL
      AND TRIM(client_shortname) <> ''
"""

_INSERT_KPI_ARCHIVE_SQL = text(
    f"""
    INSERT INTO {TABLE_KPI_ARCHIVE} (
        client_shortname, month_start, type, quantity_expected, quantity_received, frozen_at
    )
    SELECT
        client_shortname,
        date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start,
        upper(coalesce(type, '')) AS type,
        sum(coalesce(quantity_expected, 0)) AS quantity_expected,
        sum(coalesce(quantity_booked, 0)) AS quantity_received,
        now()
    FROM mintsoft_asn_analytics
    WHERE booked_in_date IS NOT NULL
      AND date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2, 3
    ON CONFLICT (client_shortname, month_start, type) DO NOTHING
    """
)

_INSERT_ONTIME_ARCHIVE_SQL = text(
    f"""
    INSERT INTO {TABLE_ONTIME_ARCHIVE} (
        client_shortname, month_start, type, total_orders, on_time_orders, late_orders, frozen_at
    )
    SELECT
        client_shortname,
        date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start,
        upper(coalesce(type, '')) AS type,
        count(DISTINCT asn_id) AS total_orders,
        count(DISTINCT asn_id) FILTER (
            WHERE upper(coalesce(on_time, '')) = 'ON TIME'
        ) AS on_time_orders,
        count(DISTINCT asn_id) FILTER (
            WHERE upper(coalesce(on_time, '')) = 'LATE'
        ) AS late_orders,
        now()
    FROM mintsoft_asn_analytics
    WHERE booked_in_date IS NOT NULL
      AND date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2, 3
    ON CONFLICT (client_shortname, month_start, type) DO NOTHING
    """
)

_DELETE_KPI_RECENT_MONTH = text(
    f"DELETE FROM {TABLE_KPI_RECENT} WHERE month_start = :month_start"
)
_DELETE_ONTIME_RECENT_MONTH = text(
    f"DELETE FROM {TABLE_ONTIME_RECENT} WHERE month_start = :month_start"
)

_INSERT_KPI_RECENT_SQL = text(
    f"""
    INSERT INTO {TABLE_KPI_RECENT} (
        client_shortname, month_start, type, quantity_expected, quantity_received, refreshed_at
    )
    SELECT
        client_shortname,
        date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start,
        upper(coalesce(type, '')) AS type,
        sum(coalesce(quantity_expected, 0)) AS quantity_expected,
        sum(coalesce(quantity_booked, 0)) AS quantity_received,
        now()
    FROM mintsoft_asn_analytics
    WHERE booked_in_date IS NOT NULL
      AND date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2, 3
    """
)

_INSERT_ONTIME_RECENT_SQL = text(
    f"""
    INSERT INTO {TABLE_ONTIME_RECENT} (
        client_shortname, month_start, type, total_orders, on_time_orders, late_orders, refreshed_at
    )
    SELECT
        client_shortname,
        date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start,
        upper(coalesce(type, '')) AS type,
        count(DISTINCT asn_id) AS total_orders,
        count(DISTINCT asn_id) FILTER (
            WHERE upper(coalesce(on_time, '')) = 'ON TIME'
        ) AS on_time_orders,
        count(DISTINCT asn_id) FILTER (
            WHERE upper(coalesce(on_time, '')) = 'LATE'
        ) AS late_orders,
        now()
    FROM mintsoft_asn_analytics
    WHERE booked_in_date IS NOT NULL
      AND date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2, 3
    """
)

_MISSING_ARCHIVE_MONTHS_SQL = text(
    """
    SELECT DISTINCT date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start
    FROM mintsoft_asn_analytics
    WHERE booked_in_date IS NOT NULL
      AND date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date < :cutoff
      AND NOT EXISTS (
          SELECT 1
          FROM inbound_monthly_ontime_archive a
          WHERE a.month_start = date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date
      )
    ORDER BY 1
    """
)


def inbound_monthly_layers_exist(*, eng: Engine | None = None) -> bool:
    db = eng or get_engine()
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT count(*) = 4
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN (
                      :kpi_a, :kpi_r, :ontime_a, :ontime_r
                  )
                """
            ),
            {
                "kpi_a": TABLE_KPI_ARCHIVE,
                "kpi_r": TABLE_KPI_RECENT,
                "ontime_a": TABLE_ONTIME_ARCHIVE,
                "ontime_r": TABLE_ONTIME_RECENT,
            },
        ).scalar()
    return bool(row)


def _freeze_month_to_archive(conn, month_start: date) -> int:
    kpi = conn.execute(_INSERT_KPI_ARCHIVE_SQL, {"month_start": month_start}).rowcount or 0
    ontime = conn.execute(_INSERT_ONTIME_ARCHIVE_SQL, {"month_start": month_start}).rowcount or 0
    conn.execute(_DELETE_KPI_RECENT_MONTH, {"month_start": month_start})
    conn.execute(_DELETE_ONTIME_RECENT_MONTH, {"month_start": month_start})
    return max(kpi, ontime)


def _refresh_recent_month(conn, month_start: date) -> int:
    conn.execute(_DELETE_KPI_RECENT_MONTH, {"month_start": month_start})
    conn.execute(_DELETE_ONTIME_RECENT_MONTH, {"month_start": month_start})
    kpi = conn.execute(_INSERT_KPI_RECENT_SQL, {"month_start": month_start}).rowcount or 0
    ontime = conn.execute(_INSERT_ONTIME_RECENT_SQL, {"month_start": month_start}).rowcount or 0
    return max(kpi, ontime)


def _backfill_missing_archive_months(conn, cutoff: date) -> list[date]:
    rows = conn.execute(_MISSING_ARCHIVE_MONTHS_SQL, {"cutoff": cutoff}).fetchall()
    frozen: list[date] = []
    for (month_start,) in rows:
        if month_start is None:
            continue
        _freeze_month_to_archive(conn, month_start)
        frozen.append(month_start)
    return frozen


def refresh_inbound_monthly_layers(
    *,
    eng: Engine | None = None,
    verbose: bool = False,
    run_at: datetime | None = None,
) -> dict[str, Any]:
    db = eng or get_engine()
    if not inbound_monthly_layers_exist(eng=db):
        logger.info(
            "Inbound monthly layers tables not found — skip (run scripts/053_inbound_monthly_kpi_layers.sql)"
        )
        return {"skipped": True}

    now = run_at or datetime.now(timezone.utc)
    recent_months = months_to_refresh_recent(run_at=now)
    freeze_months = months_to_freeze(run_at=now)
    cutoff = archive_cutoff_exclusive(run_at=now)

    if verbose:
        print(
            f"  Inbound monthly layers — recent {recent_months}; "
            f"freeze {freeze_months or '—'}; archive < {cutoff.isoformat()}",
            flush=True,
        )

    recent_rows = 0
    frozen_rows = 0
    backfilled: list[date] = []

    with db.begin() as conn:
        backfilled = _backfill_missing_archive_months(conn, cutoff)
        for month_start in freeze_months:
            frozen_rows += _freeze_month_to_archive(conn, month_start)
        for month_start in recent_months:
            recent_rows += _refresh_recent_month(conn, month_start)

    summary = {
        "skipped": False,
        "recent_months": [m.isoformat() for m in recent_months],
        "freeze_months": [m.isoformat() for m in freeze_months],
        "archive_cutoff_exclusive": cutoff.isoformat(),
        "recent_client_months_upserted": recent_rows,
        "frozen_client_months": frozen_rows,
        "backfilled_archive_months": [m.isoformat() for m in backfilled],
    }
    if verbose:
        print(
            f"  Inbound monthly layers OK — recent rows ~{recent_rows}; "
            f"frozen ~{frozen_rows}; backfill months {len(backfilled)}",
            flush=True,
        )
    logger.info("Inbound monthly layers refreshed: %s", summary)
    return summary
