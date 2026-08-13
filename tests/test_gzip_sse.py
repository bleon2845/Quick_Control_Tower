from api.app.middleware.gzip import should_skip_gzip


def test_sse_paths_skip_gzip() -> None:
    assert should_skip_gzip("/api/kpi/outbound/stream") is True
    assert should_skip_gzip("/api/kpi/inbound/snapshot/stream") is True
    assert should_skip_gzip("/api/finance/stream") is True


def test_regular_paths_use_gzip() -> None:
    assert should_skip_gzip("/health") is False
    assert should_skip_gzip("/api/health") is False
    assert should_skip_gzip("/api/kpi/outbound/summary") is False
