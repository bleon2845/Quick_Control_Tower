"""Tests for outbound summary period-over-period deltas."""

from __future__ import annotations

import pandas as pd

from services.outbound_summary_deltas import (
    build_summary_deltas,
    compute_pct_change,
    resolve_comparison_context,
)


def test_compute_pct_change_handles_zero_prior() -> None:
    assert compute_pct_change(0, 0) is None
    assert compute_pct_change(10, 0) == 100.0
    assert compute_pct_change(110, 100) == 10.0


def test_build_summary_deltas_includes_prior_value() -> None:
    deltas = build_summary_deltas(
        {"total_orders": 228},
        {"total_orders": 191},
        "vs. prior month",
    )
    assert deltas["total_orders"]["priorValue"] == 191
    assert deltas["total_orders"]["unit"] == "orders"
    assert deltas["on_time_pct"]["valueKind"] == "percent"


def test_build_summary_deltas_inverse_late_metric() -> None:
    deltas = build_summary_deltas(
        {"late_pct": 12.0},
        {"late_pct": 10.0},
        "vs. prior month",
    )
    assert deltas["late_pct"]["pctChange"] == 20.0
    assert deltas["late_pct"]["direction"] == "up"
    assert deltas["late_pct"]["sentiment"] == "negative"


def test_build_summary_deltas_flat_threshold() -> None:
    deltas = build_summary_deltas(
        {"total_orders": 1005},
        {"total_orders": 1000},
        "vs. prior month",
    )
    assert deltas["total_orders"]["pctChange"] == 0.5
    assert deltas["total_orders"]["direction"] == "flat"
    assert deltas["total_orders"]["sentiment"] == "neutral"


def test_resolve_comparison_context_prior_month_with_year() -> None:
    df = pd.DataFrame(
        {
            "DESPATCHDATE": pd.to_datetime(["2026-02-15", "2026-01-10"]),
            "CLIENTSHORTNAME": ["LANDERS", "LANDERS"],
        }
    )
    context = resolve_comparison_context(
        df,
        year="2026",
        month="February",
        period="All",
        client="LANDERS",
    )
    assert context is not None
    assert context.comparison_label == "vs. prior month"
    assert context.df_current_delta is None
    assert len(context.df_prior) == 1


def test_resolve_comparison_context_all_filters_uses_latest_month_pair() -> None:
    df = pd.DataFrame(
        {
            "DESPATCHDATE": pd.to_datetime(["2026-03-05", "2026-02-12", "2026-01-08"]),
            "CLIENTSHORTNAME": ["LANDERS", "LANDERS", "LANDERS"],
        }
    )
    context = resolve_comparison_context(
        df,
        year="All",
        month="All",
        period="All",
        client="LANDERS",
    )
    assert context is not None
    assert context.comparison_label == "vs. prior month"
    assert context.df_current_delta is not None
    assert len(context.df_current_delta) == 1
    assert len(context.df_prior) == 1
