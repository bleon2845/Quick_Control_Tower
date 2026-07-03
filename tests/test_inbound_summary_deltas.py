"""Tests for inbound summary delta helpers."""

from __future__ import annotations

from services.inbound_summary_deltas import (
    INBOUND_SUMMARY_DELTA_METRICS,
    _build_inbound_metric_deltas,
    _delta_sentiment,
)


def test_inbound_late_pct_inverse_sentiment() -> None:
    assert _delta_sentiment(10.0, "late_pct") == "negative"
    assert _delta_sentiment(-10.0, "late_pct") == "positive"


def test_inbound_on_time_pct_improving_sentiment() -> None:
    assert _delta_sentiment(5.0, "on_time_pct") == "positive"


def test_build_inbound_metric_deltas_includes_prior_value() -> None:
    deltas = _build_inbound_metric_deltas(
        {"total_orders": 120, "on_time_pct": 80.0},
        {"total_orders": 100, "on_time_pct": 70.0},
        "vs. prior month",
    )
    assert deltas["total_orders"]["priorValue"] == 100
    assert deltas["total_orders"]["pctChange"] == 20.0
    assert set(deltas.keys()) == set(INBOUND_SUMMARY_DELTA_METRICS)
