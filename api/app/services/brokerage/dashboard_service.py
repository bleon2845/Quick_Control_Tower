"""Brokerage meta / summary / charts / tables services."""

from __future__ import annotations

from typing import Any

from api.app.services.brokerage.common import BrokerageFilterParams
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
    return build_meta_from_frame(load_brokerage_analytics())


def build_brokerage_summary(params: BrokerageFilterParams) -> dict[str, Any]:
    return build_summary(
        load_brokerage_analytics(),
        mode=params.mode,
        comercial=params.comercial,
    )


def build_brokerage_charts(params: BrokerageFilterParams) -> dict[str, Any]:
    return build_charts(
        load_brokerage_analytics(),
        mode=params.mode,
        comercial=params.comercial,
    )


def build_brokerage_tables(params: BrokerageFilterParams) -> dict[str, Any]:
    df = load_brokerage_analytics()
    return {
        "booking": build_booking_rows(df, mode=params.mode, comercial=params.comercial),
        "transit": build_transit_rows(
            df,
            mode=params.mode,
            comercial=params.comercial,
            transit_status=params.transit_status,
        ),
        "clients": build_clients(
            df,
            mode=params.mode,
            comercial=params.comercial,
            client=params.client,
        ),
        "ranking": build_ranking(df, mode=params.mode, comercial=params.comercial),
    }
