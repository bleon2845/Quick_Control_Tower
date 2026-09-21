"""In-memory TTL + LRU cache for KPI analytics DataFrames."""

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable, Literal

import pandas as pd

from api.app.services.kpi.observability import record_cache_access

DatasetKey = Literal["inbound", "outbound", "commercial", "brokerage"]

TTL_SECONDS = 300
_DEFAULT_MAX_ENTRIES = 8
_MAX_ENTRIES_CAP = 32


def _parse_max_entries(raw: str | None) -> int:
    try:
        value = int(raw) if raw is not None and str(raw).strip() else _DEFAULT_MAX_ENTRIES
    except (TypeError, ValueError):
        value = _DEFAULT_MAX_ENTRIES
    return max(1, min(value, _MAX_ENTRIES_CAP))


MAX_ENTRIES = _parse_max_entries(os.getenv("QCT_KPI_DF_CACHE_MAX_ENTRIES"))


@dataclass
class _CacheEntry:
    dataframe: pd.DataFrame
    refresh_token: str
    loaded_at: float


_cache: OrderedDict[str, _CacheEntry] = OrderedDict()
_lock = threading.Lock()


def _cache_key(dataset: DatasetKey, variant: str) -> str:
    return f"{dataset}::{variant}" if variant else dataset


def _evict_expired(now: float) -> None:
    expired = [key for key, entry in _cache.items() if now - entry.loaded_at >= TTL_SECONDS]
    for key in expired:
        _cache.pop(key, None)


def _store(key: str, entry: _CacheEntry) -> None:
    _cache[key] = entry
    _cache.move_to_end(key)
    while len(_cache) > MAX_ENTRIES:
        _cache.popitem(last=False)


def invalidate_analytics_cache(dataset: DatasetKey | None = None) -> None:
    """Clear cached analytics (e.g. when user clicks Refresh)."""
    with _lock:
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

    with _lock:
        _evict_expired(now)
        entry = _cache.get(key)
        if (
            entry is not None
            and entry.refresh_token == token
            and (now - entry.loaded_at) < TTL_SECONDS
        ):
            _cache.move_to_end(key)
            record_cache_access(layer="dataframe", hit=True)
            return entry.dataframe

    record_cache_access(layer="dataframe", hit=False)
    df = loader()
    loaded_at = time.monotonic()
    with _lock:
        _evict_expired(loaded_at)
        _store(key, _CacheEntry(dataframe=df, refresh_token=token, loaded_at=loaded_at))
    return df
