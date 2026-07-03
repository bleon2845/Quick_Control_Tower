"""
Outbound monthly KPI — two layers (archive + recent).

Archive: meses cerrados; se congelan una vez y no se recalculan.
Recent: meses vivos; se recalculan en cada ETL.

Reglas (``ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY``, default 5):

- Días 1–N del mes: recent = mes anterior + mes actual (2 meses).
- Día N+1 en adelante: recent = solo mes actual; el mes anterior pasa a archive.

Ej. 2 jul 2026 → recent jun+jul; archive may y anteriores.
Ej. 10 jul 2026 → recent jul; jun se congela en archive.
"""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import get_engine

logger = logging.getLogger("qct.outbound.monthly_layers")

TABLE_KPI_ARCHIVE = "outbound_monthly_kpi_archive"
TABLE_KPI_RECENT = "outbound_monthly_kpi_recent"
TABLE_ONTIME_ARCHIVE = "outbound_monthly_ontime_archive"
TABLE_ONTIME_RECENT = "outbound_monthly_ontime_recent"

_DEFAULT_BOUNDARY_DAY = 5

_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE = """
      AND client_shortname IS NOT NULL
      AND TRIM(client_shortname) <> ''
"""

_INSERT_KPI_ARCHIVE_SQL = text(
    f"""
    INSERT INTO {TABLE_KPI_ARCHIVE} (
        client_shortname, month_start, despatched_orders, despatched_units, frozen_at
    )
    SELECT
        client_shortname,
        date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start,
        count(DISTINCT order_number) FILTER (WHERE order_status_name = 'DESPATCHED') AS despatched_orders,
        sum(coalesce(item_quantity, 0)) FILTER (WHERE order_status_name = 'DESPATCHED') AS despatched_units,
        now()
    FROM mintsoft_orders_analytics
    WHERE despatch_date IS NOT NULL
      AND date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2
    ON CONFLICT (client_shortname, month_start) DO NOTHING
    """
)

_INSERT_ONTIME_ARCHIVE_SQL = text(
    f"""
    INSERT INTO {TABLE_ONTIME_ARCHIVE} (
        client_shortname, month_start, total_orders, on_time_orders, late_orders, frozen_at
    )
    SELECT
        client_shortname,
        date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start,
        count(DISTINCT order_number) FILTER (WHERE order_status_name = 'DESPATCHED') AS total_orders,
        count(DISTINCT order_number) FILTER (
            WHERE order_status_name = 'DESPATCHED' AND upper(coalesce(ontime, '')) = 'ON TIME'
        ) AS on_time_orders,
        count(DISTINCT order_number) FILTER (
            WHERE order_status_name = 'DESPATCHED' AND upper(coalesce(ontime, '')) = 'LATE'
        ) AS late_orders,
        now()
    FROM mintsoft_orders_analytics
    WHERE despatch_date IS NOT NULL
      AND date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2
    ON CONFLICT (client_shortname, month_start) DO NOTHING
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
        client_shortname, month_start, despatched_orders, despatched_units, refreshed_at
    )
    SELECT
        client_shortname,
        date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start,
        count(DISTINCT order_number) FILTER (WHERE order_status_name = 'DESPATCHED') AS despatched_orders,
        sum(coalesce(item_quantity, 0)) FILTER (WHERE order_status_name = 'DESPATCHED') AS despatched_units,
        now()
    FROM mintsoft_orders_analytics
    WHERE despatch_date IS NOT NULL
      AND date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2
    """
)

_INSERT_ONTIME_RECENT_SQL = text(
    f"""
    INSERT INTO {TABLE_ONTIME_RECENT} (
        client_shortname, month_start, total_orders, on_time_orders, late_orders, refreshed_at
    )
    SELECT
        client_shortname,
        date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start,
        count(DISTINCT order_number) FILTER (WHERE order_status_name = 'DESPATCHED') AS total_orders,
        count(DISTINCT order_number) FILTER (
            WHERE order_status_name = 'DESPATCHED' AND upper(coalesce(ontime, '')) = 'ON TIME'
        ) AS on_time_orders,
        count(DISTINCT order_number) FILTER (
            WHERE order_status_name = 'DESPATCHED' AND upper(coalesce(ontime, '')) = 'LATE'
        ) AS late_orders,
        now()
    FROM mintsoft_orders_analytics
    WHERE despatch_date IS NOT NULL
      AND date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date = :month_start
      {_ANALYTICS_HAS_CLIENT_SHORTNAME_WHERE}
    GROUP BY client_shortname, 2
    """
)

_MISSING_ARCHIVE_MONTHS_SQL = text(
    """
    SELECT DISTINCT date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start
    FROM mintsoft_orders_analytics
    WHERE despatch_date IS NOT NULL
      AND date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date < :cutoff
      AND NOT EXISTS (
          SELECT 1
          FROM outbound_monthly_ontime_archive a
          WHERE a.month_start = date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date
      )
    ORDER BY 1
    """
)


def _boundary_day() -> int:
    raw = os.environ.get("ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY", str(_DEFAULT_BOUNDARY_DAY)).strip()
    try:
        return max(1, min(28, int(raw)))
    except ValueError:
        return _DEFAULT_BOUNDARY_DAY


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _previous_month(month_start: date) -> date:
    return _month_start(month_start - timedelta(days=1))


def months_to_refresh_recent(*, run_at: datetime | None = None) -> list[date]:
    """
    Meses que se recalculan en ``*_recent`` en esta corrida.

    Días 1–N: mes anterior + mes actual. Resto del mes: solo mes actual.
    """
    now = run_at or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    current = _month_start(today)
    if today.day <= _boundary_day():
        return sorted([_previous_month(current), current])
    return [current]


def archive_cutoff_exclusive(*, run_at: datetime | None = None) -> date:
    """Meses en archive son estrictamente anteriores a este ``month_start``."""
    return min(months_to_refresh_recent(run_at=run_at))


def months_to_freeze(*, run_at: datetime | None = None) -> list[date]:
    """Tras el día N, el mes anterior sale de recent y se congela en archive."""
    now = run_at or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    if today.day <= _boundary_day():
        return []
    return [_previous_month(_month_start(today))]


def outbound_monthly_layers_exist(*, eng: Engine | None = None) -> bool:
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


def refresh_outbound_monthly_layers(
    *,
    eng: Engine | None = None,
    verbose: bool = False,
    run_at: datetime | None = None,
) -> dict[str, Any]:
    """
    Actualiza capas archive + recent según calendario.

    Returns summary dict with months refreshed, frozen, and backfilled.
    """
    db = eng or get_engine()
    if not outbound_monthly_layers_exist(eng=db):
        logger.info("Outbound monthly layers tables not found — skip (run scripts/051_outbound_monthly_kpi_layers.sql)")
        return {"skipped": True}

    now = run_at or datetime.now(timezone.utc)
    recent_months = months_to_refresh_recent(run_at=now)
    freeze_months = months_to_freeze(run_at=now)
    cutoff = archive_cutoff_exclusive(run_at=now)

    if verbose:
        print(
            f"  Outbound monthly layers — recent {recent_months}; "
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
            f"  Outbound monthly layers OK — recent rows ~{recent_rows}; "
            f"frozen ~{frozen_rows}; backfill months {len(backfilled)}",
            flush=True,
        )
    logger.info("Outbound monthly layers refreshed: %s", summary)
    return summary
