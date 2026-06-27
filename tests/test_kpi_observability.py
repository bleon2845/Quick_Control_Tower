"""Tests for KPI observability metrics."""

from api.app.services.kpi.observability import record_cache_access, record_latency_ms, snapshot_metrics


def test_snapshot_metrics_cache_and_latency() -> None:
    record_cache_access(layer="response", hit=True)
    record_cache_access(layer="response", hit=False)
    record_cache_access(layer="dataframe", hit=True)
    record_latency_ms(100.0, section="summary")
    record_latency_ms(500.0, section="summary")
    record_latency_ms(900.0, section="charts")

    snap = snapshot_metrics()
    assert snap["cache"]["response"]["hits"] >= 1
    assert snap["cache"]["response"]["misses"] >= 1
    assert snap["latency_ms"]["count"] >= 3
    assert snap["sections"]["summary"]["count"] >= 2
