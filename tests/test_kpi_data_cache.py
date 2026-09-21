from pandas import DataFrame

from api.app.services.kpi import data_cache
from api.app.services.kpi.data_cache import (
    DatasetKey,
    get_cached_analytics,
    invalidate_analytics_cache,
)


def _load(
    variant: str,
    value: int,
    *,
    dataset: DatasetKey = "outbound",
    token: str = "t1",
) -> DataFrame:
    return get_cached_analytics(
        dataset,
        loader=lambda: DataFrame({"a": [value]}),
        refresh_token_fn=lambda: token,
        variant=variant,
    )


def test_invalidate_clears_filter_variants() -> None:
    invalidate_analytics_cache()
    get_cached_analytics(
        "outbound",
        loader=lambda: DataFrame({"a": [1]}),
        refresh_token_fn=lambda: "t1",
        variant="y=2026|c=All",
    )
    get_cached_analytics(
        "inbound",
        loader=lambda: DataFrame({"b": [2]}),
        refresh_token_fn=lambda: "t1",
    )
    invalidate_analytics_cache("outbound")
    outbound = get_cached_analytics(
        "outbound",
        loader=lambda: DataFrame({"a": [99]}),
        refresh_token_fn=lambda: "t1",
        variant="y=2026|c=All",
    )
    inbound = get_cached_analytics(
        "inbound",
        loader=lambda: DataFrame({"b": [2]}),
        refresh_token_fn=lambda: "t1",
    )
    assert list(outbound["a"]) == [99]
    assert list(inbound["b"]) == [2]
    invalidate_analytics_cache()


def test_lru_evicts_oldest_when_over_max() -> None:
    invalidate_analytics_cache()
    original = data_cache.MAX_ENTRIES
    data_cache.MAX_ENTRIES = 3
    try:
        _load("y=2024|c=All", 1)
        _load("y=2025|c=All", 2)
        _load("y=2026|c=All", 3)
        assert len(data_cache._cache) == 3
        _load("y=2026|c=LANDERS", 4)
        assert len(data_cache._cache) == 3
        assert "outbound::y=2024|c=All" not in data_cache._cache
        reloaded = _load("y=2024|c=All", 99)
        assert list(reloaded["a"]) == [99]
    finally:
        data_cache.MAX_ENTRIES = original
        invalidate_analytics_cache()


def test_lru_keeps_recently_used_entry() -> None:
    invalidate_analytics_cache()
    original = data_cache.MAX_ENTRIES
    data_cache.MAX_ENTRIES = 3
    try:
        _load("a", 1)
        _load("b", 2)
        _load("c", 3)
        _load("a", 1)
        _load("d", 4)
        assert "outbound::b" not in data_cache._cache
        assert "outbound::a" in data_cache._cache
        hit = _load("a", 99)
        assert list(hit["a"]) == [1]
    finally:
        data_cache.MAX_ENTRIES = original
        invalidate_analytics_cache()


def test_expired_entries_are_purged_on_unrelated_get() -> None:
    invalidate_analytics_cache()
    _load("old", 1)
    _load("fresh", 2)
    old_key = "outbound::old"
    data_cache._cache[old_key].loaded_at -= data_cache.TTL_SECONDS + 1
    _load("fresh", 2)
    assert old_key not in data_cache._cache
    reloaded = _load("old", 99)
    assert list(reloaded["a"]) == [99]
    invalidate_analytics_cache()
