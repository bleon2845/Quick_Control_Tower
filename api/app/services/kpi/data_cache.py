"""In-memory TTL cache for KPI analytics DataFrames."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Literal

import pandas as pd

from api.app.services.kpi.observability import record_cache_access

DatasetKey = Literal["inbound", "outbound", "commercial", "brokerage"]

TTL_SECONDS = 300


@dataclass
class _CacheEntry:
    dataframe: pd.DataFrame
    refresh_token: str
    loaded_at: float


_cache: dict[str, _CacheEntry] = {}


def _cache_key(dataset: DatasetKey, variant: str) -> str:
    return f"{dataset}::{variant}" if variant else dataset


def invalidate_analytics_cache(dataset: DatasetKey | None = None) -> None:
    """Clear cached analytics (e.g. when user clicks Refresh)."""
    if dataset is None:
        _cache.clear()
        return
    prefix = f"{dataset}::"
    for key in list(_cache):
        if key == dataset or key.startswith(prefix):
            _cache.pop(key, None)


def get_cached_analytics(
    dataset: DatasetKey,
    *,
    loader: Callable[[], pd.DataFrame],
    refresh_token_fn: Callable[[], str],
    variant: str = "",
) -> pd.DataFrame:
    """Return analytics DataFrame, loading from PostgreSQL at most once per TTL/token."""
    token = refresh_token_fn()
    now = time.monotonic()
    key = _cache_key(dataset, variant)
    entry = _cache.get(key)

    if (
        entry is not None
        and entry.refresh_token == token
        and (now - entry.loaded_at) < TTL_SECONDS
    ):
        record_cache_access(layer="dataframe", hit=True)
        return entry.dataframe

    record_cache_access(layer="dataframe", hit=False)
    df = loader()
    _cache[key] = _CacheEntry(dataframe=df, refresh_token=token, loaded_at=now)
    return df
