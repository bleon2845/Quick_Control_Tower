from pandas import DataFrame

from api.app.services.kpi.data_cache import (
    get_cached_analytics,
    invalidate_analytics_cache,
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
