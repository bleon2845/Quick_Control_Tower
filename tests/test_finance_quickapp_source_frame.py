"""quickapp_analytics_source_frame — required by finance Analysis pipeline."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd

from services.finance_multisuser import quickapp_analytics_source_frame


def test_quickapp_analytics_source_frame_returns_matrix_frame() -> None:
    used = pd.DataFrame([{"services_lines_name": "FTL", "Precio Total": 10.0}])
    result = SimpleNamespace(bi_smart_used_in_matrix=used)
    out = quickapp_analytics_source_frame(result)  # type: ignore[arg-type]
    assert out is used


def test_quickapp_analytics_source_frame_none_returns_empty() -> None:
    result = SimpleNamespace(bi_smart_used_in_matrix=None, bi_smart_month_raw=None)
    out = quickapp_analytics_source_frame(result)  # type: ignore[arg-type]
    assert isinstance(out, pd.DataFrame)
    assert out.empty


def test_quickapp_analytics_source_frame_uses_month_raw_when_matrix_is_empty() -> None:
    raw = pd.DataFrame([{"services_lines_name": "FTL", "Precio Total": 10.0}])
    result = SimpleNamespace(bi_smart_used_in_matrix=None, bi_smart_month_raw=raw)
    out = quickapp_analytics_source_frame(result)  # type: ignore[arg-type]
    assert out is raw
