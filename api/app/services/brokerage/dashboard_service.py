"""Brokerage meta / summary / charts / tables services."""

from __future__ import annotations

from typing import Any

from api.app.services.brokerage.common import (
    BrokerageFilterParams,
    month_booked_bounds,
    resolve_period,
    year_booked_bounds,
)
from api.app.services.brokerage.data_service import load_brokerage_analytics
from services.brokerage_analysis import (
    build_booking_rows,
    build_charts,
    build_clients,
    build_meta_from_frame,
    build_ranking,
    build_summary,
    build_transit_rows,
)


def build_brokerage_meta() -> dict[str, Any]:
    from services.brokerage_quotes_panel import build_quotes_last_sync

    meta = build_meta_from_frame(load_brokerage_analytics())
    meta["quotesLastSync"] = build_quotes_last_sync()
    return meta


def build_brokerage_summary(params: BrokerageFilterParams) -> dict[str, Any]:
    df = load_brokerage_analytics()
    year, month = resolve_period(params.year, params.month)
    date_from, date_to = month_booked_bounds(year, month)
    summary = build_summary(
        df,
        mode=params.mode,
        comercial=params.comercial,
        bdm=params.bdm,
        assigned_bdm=params.assigned_bdm,
        date_from=date_from,
        date_to=date_to,
    )
    year_from, year_to = year_booked_bounds(year)
    year_scope = build_summary(
        df,
        mode=params.mode,
        comercial=params.comercial,
        bdm=params.bdm,
        assigned_bdm=params.assigned_bdm,
        date_from=year_from,
        date_to=year_to,
    )
    summary["promedioMensual"] = year_scope["promedioMensual"]
    return summary


def build_brokerage_summary_panel(params: BrokerageFilterParams) -> dict[str, Any]:
    """Transport Summary tab: Primus + QuickApp by service line (YTD through the selected month)."""
    from services.brokerage_summary_panel import build_transport_summary_panel

    year, month = resolve_period(params.year, params.month)
    return build_transport_summary_panel(
        load_brokerage_analytics(),
        year=year,
        month=month,
        mode=params.mode,
        comercial=params.comercial,
        bdm=params.bdm,
        assigned_bdm=params.assigned_bdm,
        client=params.client,
    )


def build_brokerage_charts(params: BrokerageFilterParams) -> dict[str, Any]:
    """Monthly chart uses the selected year; other chart series follow year scope too."""
    year, _month = resolve_period(params.year, params.month)
    date_from, date_to = year_booked_bounds(year)
    return build_charts(
        load_brokerage_analytics(),
        mode=params.mode,
        comercial=params.comercial,
        bdm=params.bdm,
        assigned_bdm=params.assigned_bdm,
        date_from=date_from,
        date_to=date_to,
    )


def build_brokerage_tables(params: BrokerageFilterParams) -> dict[str, Any]:
    df = load_brokerage_analytics()
    year, month = resolve_period(params.year, params.month)
    date_from, date_to = month_booked_bounds(year, month)
    return {
        "booking": build_booking_rows(
            df,
            mode=params.mode,
            comercial=params.comercial,
            bdm=params.bdm,
            assigned_bdm=params.assigned_bdm,
            date_from=date_from,
            date_to=date_to,
        ),
        "transit": build_transit_rows(
            df,
            mode=params.mode,
            comercial=params.comercial,
            bdm=params.bdm,
            assigned_bdm=params.assigned_bdm,
            transit_status=params.transit_status,
            date_from=date_from,
            date_to=date_to,
        ),
        "clients": build_clients(
            df,
            mode=params.mode,
            comercial=params.comercial,
            client=params.client,
            bdm=params.bdm,
            assigned_bdm=params.assigned_bdm,
            date_from=date_from,
            date_to=date_to,
        ),
        "ranking": build_ranking(
            df,
            mode=params.mode,
            comercial=params.comercial,
            bdm=params.bdm,
            assigned_bdm=params.assigned_bdm,
            date_from=date_from,
            date_to=date_to,
        ),
    }
