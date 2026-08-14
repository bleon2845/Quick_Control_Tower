"""Tests for QuickApp analytics source selection and attach read-only path."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd

from services.finance_multisuser import (
    attach_quickapp_details,
    quickapp_analytics_source_frame,
)


def test_quickapp_analytics_source_prefers_used_when_present() -> None:
    used = pd.DataFrame([{"x": 1}])
    raw = pd.DataFrame([{"x": 2}, {"x": 3}])
    result = SimpleNamespace(bi_smart_used_in_matrix=used, bi_smart_month_raw=raw)
    out = quickapp_analytics_source_frame(result)  # type: ignore[arg-type]
    assert len(out) == 1


def test_quickapp_analytics_source_falls_back_to_raw_when_used_empty() -> None:
    used = pd.DataFrame()
    raw = pd.DataFrame([{"x": 1}, {"x": 2}])
    result = SimpleNamespace(bi_smart_used_in_matrix=used, bi_smart_month_raw=raw)
    out = quickapp_analytics_source_frame(result)  # type: ignore[arg-type]
    assert len(out) == 2


def test_attach_quickapp_details_does_not_refresh_when_empty(
    monkeypatch,
) -> None:
    calls: list[str] = []

    monkeypatch.setattr(
        "services.finance_multisuser.load_quickapp_analytics_dataframe",
        lambda **_k: pd.DataFrame(),
    )
    monkeypatch.setattr(
        "services.finance_multisuser.load_quickapp_service_classification_dataframe",
        lambda **_k: pd.DataFrame(),
    )

    def _fail_analytics(*_a, **_k):
        calls.append("analytics")
        raise AssertionError("refresh_quickapp_analytics should not run on attach")

    def _fail_classification(*_a, **_k):
        calls.append("classification")
        raise AssertionError("refresh classification should not run on attach")

    monkeypatch.setattr(
        "services.finance_multisuser.refresh_quickapp_analytics_for_period",
        _fail_analytics,
        raising=False,
    )
    monkeypatch.setattr(
        "services.finance_multisuser.refresh_quickapp_service_classification_for_period",
        _fail_classification,
        raising=False,
    )

    result = SimpleNamespace(
        bi_smart_used_in_matrix=pd.DataFrame([{"a": 1}]),
        bi_smart_month_raw=pd.DataFrame([{"a": 1}]),
        quickapp_analytics=None,
        quickapp_service_classification=None,
        quickapp_fecha_solicitud_through=None,
    )
    out = attach_quickapp_details(result, year=2026, month=7)  # type: ignore[arg-type]
    assert calls == []
    assert out.quickapp_analytics is None
    assert out.quickapp_service_classification is None
