"""In-memory TTL cache for KPI analytics DataFrames (mirrors Streamlit @st.cache_data)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Literal

import pandas as pd

from api.app.services.kpi.observability import record_cache_access

DatasetKey = Literal["inbound", "outbound", "commercial"]

TTL_SECONDS = 300


@dataclass
class _CacheEntry:
    dataframe: pd.DataFrame
    refresh_token: str
    loaded_at: float


_cache: dict[DatasetKey, _CacheEntry] = {}


def invalidate_analytics_cache(dataset: DatasetKey | None = None) -> None:
    """Clear cached analytics (e.g. when user clicks Refresh)."""
    if dataset is None:
        _cache.clear()
        return
    _cache.pop(dataset, None)


def get_cached_analytics(
    dataset: DatasetKey,
    *,
    loader: Callable[[], pd.DataFrame],
    refresh_token_fn: Callable[[], str],
) -> pd.DataFrame:
    """Return analytics DataFrame, loading from PostgreSQL at most once per TTL/token."""
    token = refresh_token_fn()
    now = time.monotonic()
    entry = _cache.get(dataset)

    if (
        entry is not None
        and entry.refresh_token == token
        and (now - entry.loaded_at) < TTL_SECONDS
    ):
        record_cache_access(layer="dataframe", hit=True)
        return entry.dataframe

    record_cache_access(layer="dataframe", hit=False)
    df = loader()
    _cache[dataset] = _CacheEntry(dataframe=df, refresh_token=token, loaded_at=now)
    return df
