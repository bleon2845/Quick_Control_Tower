"""Warm KPI caches after ETL sync — preloads DataFrames and default filter responses."""

from __future__ import annotations

import logging
from typing import Literal

from api.app.services.kpi.common import KpiFilterParams
from api.app.services.kpi.data_cache import get_cached_analytics, invalidate_analytics_cache
from api.app.services.kpi.response_cache import invalidate_response_cache
from services.etl.mintsoft_asn_analytics_transform import (
    get_analytics_refresh_token as inbound_refresh_token,
    load_analytics_dataframe as load_inbound_df,
)
from services.etl.mintsoft_orders_analytics_transform import (
    get_analytics_refresh_token as outbound_refresh_token,
    load_analytics_dataframe as load_outbound_df,
)

logger = logging.getLogger("qct.kpi.warm")

DatasetKey = Literal["inbound", "outbound"]

_LOADERS = {
    "inbound": (load_inbound_df, inbound_refresh_token),
    "outbound": (load_outbound_df, outbound_refresh_token),
}


def warm_kpi_caches(datasets: list[DatasetKey] | None = None) -> None:
    """Preload analytics DataFrames into memory after ETL refresh."""
    targets = datasets or ["inbound", "outbound"]
    for dataset in targets:
        loader, token_fn = _LOADERS[dataset]
        try:
            invalidate_analytics_cache(dataset)
            invalidate_response_cache(dataset)
            if dataset == "outbound":
                df = get_cached_analytics(
                    dataset,
                    loader=lambda: load_outbound_df(year="All", client="All"),
                    refresh_token_fn=token_fn,
                    variant="y=All|c=All",
                )
            else:
                df = get_cached_analytics(
                    dataset, loader=loader, refresh_token_fn=token_fn
                )
            logger.info("Warmed KPI dataframe cache for %s (%s rows)", dataset, len(df))
        except Exception:
            logger.exception("Failed to warm KPI cache for %s", dataset)


def warm_default_filter_responses() -> None:
    """Optional: warm summary sections for All/All/All/All (company-wide default)."""
    from api.app.services.kpi.inbound_service import build_inbound_summary
    from api.app.services.kpi.outbound_service import build_outbound_summary
    from services.app_auth_store import find_user_by_id

    user = find_user_by_id(1)
    if user is None:
        return

    params = KpiFilterParams(
        year="All",
        month="All",
        period="All",
        client="All",
        data_source="postgresql",
    )
    try:
        build_inbound_summary(user, params)
        build_outbound_summary(user, params)
        logger.info("Warmed default KPI summary responses")
    except Exception:
        logger.exception("Failed to warm default KPI summary responses")
