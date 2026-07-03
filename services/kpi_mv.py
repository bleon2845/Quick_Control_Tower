"""KPI materialized views — refresh and fast chart queries with pandas fallback."""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import get_engine

logger = logging.getLogger("qct.kpi.mv")

MV_INBOUND_EXPECTED = "mv_inbound_monthly_kpi"
MV_INBOUND_ONTIME = "mv_inbound_monthly_ontime"
MV_OUTBOUND_MONTHLY_KPI = "mv_outbound_monthly_kpi"
MV_OUTBOUND_MONTHLY = "mv_outbound_monthly_ontime"


def refresh_kpi_materialized_views(
    *,
    eng: Engine | None = None,
    outbound_verbose: bool = False,
    inbound_verbose: bool = False,
) -> None:
    """Refresh KPI monthly layers; legacy MV REFRESH only when layer tables are missing."""
    db = eng or get_engine()

    from services.inbound_monthly_kpi_layers import refresh_inbound_monthly_layers
    from services.outbound_monthly_kpi_layers import refresh_outbound_monthly_layers

    outbound_summary = refresh_outbound_monthly_layers(eng=db, verbose=outbound_verbose)
    if outbound_summary.get("skipped"):
        with db.connect() as conn:
            for view in (MV_OUTBOUND_MONTHLY_KPI, MV_OUTBOUND_MONTHLY):
                exists = conn.execute(
                    text(
                        "SELECT 1 FROM pg_matviews WHERE schemaname = 'public' AND matviewname = :name"
                    ),
                    {"name": view},
                ).scalar()
                if not exists:
                    logger.info(
                        "MV %s not found — skip refresh (run scripts/045 or 051)",
                        view,
                    )
                    continue
                try:
                    conn.execute(text(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view}"))
                except Exception:
                    conn.execute(text(f"REFRESH MATERIALIZED VIEW {view}"))
                conn.commit()
                logger.info("Refreshed materialized view %s (legacy fallback)", view)

    inbound_summary = refresh_inbound_monthly_layers(eng=db, verbose=inbound_verbose)
    if inbound_summary.get("skipped"):
        inbound_views = [MV_INBOUND_EXPECTED, MV_INBOUND_ONTIME]
        with db.connect() as conn:
            for view in inbound_views:
                exists = conn.execute(
                    text(
                        "SELECT 1 FROM pg_matviews WHERE schemaname = 'public' AND matviewname = :name"
                    ),
                    {"name": view},
                ).scalar()
                if not exists:
                    logger.info(
                        "MV %s not found — skip refresh (run scripts/045 or 053)",
                        view,
                    )
                    continue
                try:
                    conn.execute(text(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view}"))
                except Exception:
                    conn.execute(text(f"REFRESH MATERIALIZED VIEW {view}"))
                conn.commit()
                logger.info("Refreshed materialized view %s (legacy fallback)", view)


def _mv_exists(conn, name: str) -> bool:
    return bool(
        conn.execute(
            text("SELECT 1 FROM pg_matviews WHERE schemaname = 'public' AND matviewname = :name"),
            {"name": name},
        ).scalar()
    )


def _client_clause(client: str) -> tuple[str, dict[str, Any]]:
    if client and client != "All":
        return "AND client_shortname = :client", {"client": client.upper()}
    return "", {}


def _year_clause(year: str, col: str = "month_start") -> tuple[str, dict[str, Any]]:
    if year and year != "All":
        return f"AND EXTRACT(YEAR FROM {col}) = :year", {"year": int(year)}
    return "", {}


def _type_clause(type_filter: str | None) -> tuple[str, dict[str, Any]]:
    if type_filter:
        return "AND type = :type", {"type": type_filter.upper()}
    return "", {}


def fetch_inbound_expected_received_mv(
    *,
    client: str = "All",
    year: str = "All",
    type_filter: str | None = None,
    eng: Engine | None = None,
) -> list[dict[str, Any]] | None:
    """Monthly expected vs received from layers or MV; None if unavailable."""
    db = eng or get_engine()
    with db.connect() as conn:
        from services.inbound_monthly_kpi_layers import inbound_monthly_layers_exist

        client_sql, client_params = _client_clause(client)
        year_sql, year_params = _year_clause(year)
        type_sql, type_params = _type_clause(type_filter)

        if inbound_monthly_layers_exist(eng=db):
            sql = f"""
                SELECT month_start,
                       SUM(quantity_expected) AS quantity_expected,
                       SUM(quantity_received) AS quantity_received
                FROM (
                    SELECT client_shortname, month_start, type, quantity_expected, quantity_received
                    FROM inbound_monthly_kpi_archive
                    UNION ALL
                    SELECT client_shortname, month_start, type, quantity_expected, quantity_received
                    FROM inbound_monthly_kpi_recent
                ) combined
                WHERE 1=1 {client_sql} {year_sql} {type_sql}
                GROUP BY month_start
                ORDER BY month_start
            """
            rows = conn.execute(text(sql), {**client_params, **year_params, **type_params}).mappings().all()
        elif _mv_exists(conn, MV_INBOUND_EXPECTED):
            sql = f"""
                SELECT month_start,
                       SUM(quantity_expected) AS quantity_expected,
                       SUM(quantity_received) AS quantity_received
                FROM {MV_INBOUND_EXPECTED}
                WHERE 1=1 {client_sql} {year_sql} {type_sql}
                GROUP BY month_start
                ORDER BY month_start
            """
            rows = conn.execute(text(sql), {**client_params, **year_params, **type_params}).mappings().all()
        else:
            return None

    if not rows:
        return []

    labels: list[str] = []
    expected: list[float] = []
    received: list[float] = []
    for row in rows:
        ms = row["month_start"]
        labels.append(pd.Timestamp(ms).strftime("%b %Y"))
        expected.append(float(row["quantity_expected"] or 0))
        received.append(float(row["quantity_received"] or 0))

    from services.kpi_chart_data import _rolling_mean

    return [
        {
            "label": labels[i],
            "expected": expected[i],
            "received": received[i],
            "expectedTrend": _rolling_mean(expected)[i],
            "receivedTrend": _rolling_mean(received)[i],
        }
        for i in range(len(labels))
    ]


def fetch_inbound_orders_ontime_mv(
    *,
    client: str = "All",
    year: str = "All",
    type_filter: str | None = None,
    eng: Engine | None = None,
) -> list[dict[str, Any]] | None:
    db = eng or get_engine()
    with db.connect() as conn:
        from services.inbound_monthly_kpi_layers import inbound_monthly_layers_exist

        client_sql, client_params = _client_clause(client)
        year_sql, year_params = _year_clause(year)
        type_sql, type_params = _type_clause(type_filter)

        if inbound_monthly_layers_exist(eng=db):
            sql = f"""
                SELECT month_start,
                       SUM(total_orders) AS total_orders,
                       SUM(on_time_orders) AS on_time_orders,
                       SUM(late_orders) AS late_orders
                FROM (
                    SELECT client_shortname, month_start, type, total_orders, on_time_orders, late_orders
                    FROM inbound_monthly_ontime_archive
                    UNION ALL
                    SELECT client_shortname, month_start, type, total_orders, on_time_orders, late_orders
                    FROM inbound_monthly_ontime_recent
                ) combined
                WHERE 1=1 {client_sql} {year_sql} {type_sql}
                GROUP BY month_start
                ORDER BY month_start
            """
            rows = conn.execute(text(sql), {**client_params, **year_params, **type_params}).mappings().all()
        elif _mv_exists(conn, MV_INBOUND_ONTIME):
            sql = f"""
                SELECT month_start,
                       SUM(total_orders) AS total_orders,
                       SUM(on_time_orders) AS on_time_orders,
                       SUM(late_orders) AS late_orders
                FROM {MV_INBOUND_ONTIME}
                WHERE 1=1 {client_sql} {year_sql} {type_sql}
                GROUP BY month_start
                ORDER BY month_start
            """
            rows = conn.execute(text(sql), {**client_params, **year_params, **type_params}).mappings().all()
        else:
            return None

    if not rows:
        return []

    total_orders: list[float] = []
    on_time_pct: list[float] = []
    result: list[dict[str, Any]] = []

    for row in rows:
        total = int(row["total_orders"] or 0)
        on_time = int(row["on_time_orders"] or 0)
        late = int(row["late_orders"] or 0)
        pct = round((on_time / total) * 100, 1) if total else 0.0
        total_orders.append(float(total))
        on_time_pct.append(pct)
        result.append(
            {
                "label": pd.Timestamp(row["month_start"]).strftime("%b %Y"),
                "totalOrders": total,
                "onTimeOrders": on_time,
                "lateOrders": late,
                "onTimePct": pct,
            }
        )

    from services.kpi_chart_data import _rolling_mean

    for i, item in enumerate(result):
        item["ordersTrend"] = _rolling_mean(total_orders)[i]
        item["onTimePctTrend"] = _rolling_mean(on_time_pct)[i]
    return result


def fetch_outbound_monthly_despatch_mv(
    *,
    client: str = "All",
    year: str = "All",
    eng: Engine | None = None,
) -> list[dict[str, Any]] | None:
    db = eng or get_engine()
    with db.connect() as conn:
        from services.outbound_monthly_kpi_layers import outbound_monthly_layers_exist

        if outbound_monthly_layers_exist(eng=db):
            client_sql, client_params = _client_clause(client)
            year_sql, year_params = _year_clause(year)
            sql = f"""
                SELECT month_start,
                       SUM(total_orders) AS total_orders,
                       SUM(on_time_orders) AS on_time_orders,
                       SUM(late_orders) AS late_orders
                FROM (
                    SELECT client_shortname, month_start, total_orders, on_time_orders, late_orders
                    FROM outbound_monthly_ontime_archive
                    UNION ALL
                    SELECT client_shortname, month_start, total_orders, on_time_orders, late_orders
                    FROM outbound_monthly_ontime_recent
                ) combined
                WHERE 1=1 {client_sql} {year_sql}
                GROUP BY month_start
                ORDER BY month_start
            """
            rows = conn.execute(text(sql), {**client_params, **year_params}).mappings().all()
        elif _mv_exists(conn, MV_OUTBOUND_MONTHLY):
            client_sql, client_params = _client_clause(client)
            year_sql, year_params = _year_clause(year)

            sql = f"""
                SELECT month_start,
                       SUM(total_orders) AS total_orders,
                       SUM(on_time_orders) AS on_time_orders,
                       SUM(late_orders) AS late_orders
                FROM {MV_OUTBOUND_MONTHLY}
                WHERE 1=1 {client_sql} {year_sql}
                GROUP BY month_start
                ORDER BY month_start
            """
            rows = conn.execute(text(sql), {**client_params, **year_params}).mappings().all()
        else:
            return None

    if not rows:
        return []

    import numpy as np

    result: list[dict[str, Any]] = []
    pcts: list[float] = []
    for row in rows:
        total = int(row["total_orders"] or 0)
        on_time = int(row["on_time_orders"] or 0)
        late = int(row["late_orders"] or 0)
        pct = round((on_time / total) * 100, 1) if total else 0.0
        pcts.append(pct)
        result.append(
            {
                "label": pd.Timestamp(row["month_start"]).strftime("%b %Y"),
                "totalOrders": total,
                "onTimeOrders": on_time,
                "lateOrders": late,
                "onTimePct": pct,
            }
        )

    if len(pcts) >= 2:
        trend = np.polyval(np.polyfit(np.arange(len(pcts)), pcts, 1), np.arange(len(pcts)))
        for i, r in enumerate(result):
            r["onTimePctTrend"] = round(float(trend[i]), 1)
    else:
        for r in result:
            r["onTimePctTrend"] = r["onTimePct"]
    return result
