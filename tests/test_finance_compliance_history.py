"""Tests for YTD compliance history helpers."""

from __future__ import annotations

import pandas as pd

from services.finance_compliance_history import (
    apply_analysis_month_ytd_overlay,
    build_ytd_executed_analysis_table,
    ytd_bl_card_metrics,
    ytd_bl_color_map,
    ytd_total_card_metrics,
    ytd_executed_growth_table_for_display,
)


def test_apply_analysis_month_ytd_overlay_replaces_last_month() -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL", "FTL"],
            "Jan 2026": [100.0, 200.0],
            "Jun 2026": [50.0, 80.0],
        }
    )
    ytd_pct = pd.DataFrame(
        {
            "BL": ["LTL", "FTL"],
            "Jan 2026": [10.0, 20.0],
            "Jun 2026": [25.0, 40.0],
        }
    )
    out, out_pct = apply_analysis_month_ytd_overlay(
        ytd,
        closing_by_bl={"LTL": 300.0, "FTL": 500.0},
        compliance_pct_by_bl={"LTL": 90.0, "FTL": 75.0},
        ytd_pct=ytd_pct,
    )
    assert out.loc[out["BL"] == "LTL", "Jun 2026"].iloc[0] == 300.0
    assert out.loc[out["BL"] == "FTL", "Jun 2026"].iloc[0] == 500.0
    assert out.loc[out["BL"] == "LTL", "Jan 2026"].iloc[0] == 100.0
    assert out_pct is not None
    assert out_pct.loc[out_pct["BL"] == "LTL", "Jun 2026"].iloc[0] == 90.0


def test_build_ytd_executed_analysis_table_avg_growth() -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL"],
            "Jan 2026": [100.0],
            "Feb 2026": [150.0],
            "Mar 2026": [200.0],
        }
    )
    table = build_ytd_executed_analysis_table(ytd)
    assert list(table.columns) == [
        "BL",
        "Jan 2026",
        "Feb 2026",
        "Feb 2026 Δ%",
        "Avg Growth %",
        "Mar 2026",
    ]
    assert table.loc[0, "Avg Growth %"] == 50.0
    assert table.loc[0, "Mar 2026"] == 200.0
    assert "Mar 2026 Δ%" not in table.columns
    assert "Mar 2026 Pace %" not in table.columns

    display = ytd_executed_growth_table_for_display(table)
    assert display.loc[0, "Feb 2026 Δ%"] == "+50.0%"
    assert display.loc[0, "Avg Growth %"] == "+50.0%"


def test_ytd_total_card_metrics_avg_growth() -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL", "FTL"],
            "Jan 2026": [100.0, 200.0],
            "Feb 2026": [150.0, 300.0],
            "Mar 2026": [200.0, 400.0],
        }
    )
    metrics = ytd_total_card_metrics(ytd)
    assert metrics["accum_through_prev"] == 750.0
    assert metrics["avg_growth_pct"] == 50.0
    assert metrics["budget_compliance_pct"] is None


def test_ytd_bl_card_metrics_budget_compliance(monkeypatch) -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL", "FTL"],
            "Jan 2026": [100.0, 200.0],
            "Feb 2026": [50.0, 100.0],
        }
    )
    monkeypatch.setattr(
        "services.finance_compliance_history.load_budget_ytd_by_bl",
        lambda *, year, through_month: {"LTL": 200.0, "FTL": 200.0},
    )
    metrics = ytd_bl_card_metrics(ytd, through_month=2, year=2026)
    assert metrics.loc["LTL", "invoiced_ytd"] == 150.0
    assert metrics.loc["LTL", "budget_ytd"] == 200.0
    assert metrics.loc["LTL", "budget_compliance_pct"] == 75.0
    assert metrics.loc["FTL", "budget_compliance_pct"] == 150.0


def test_ytd_total_card_metrics_budget_compliance(monkeypatch) -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL", "FTL"],
            "Jan 2026": [100.0, 200.0],
            "Feb 2026": [50.0, 100.0],
        }
    )
    monkeypatch.setattr(
        "services.finance_compliance_history.load_budget_ytd_by_bl",
        lambda *, year, through_month: {"LTL": 200.0, "FTL": 200.0},
    )
    metrics = ytd_total_card_metrics(ytd, year=2026, through_month=2)
    assert metrics["invoiced_ytd"] == 450.0
    assert metrics["budget_ytd"] == 400.0
    assert metrics["budget_compliance_pct"] == 112.5


def test_ytd_bl_color_map_ranks_by_total() -> None:
    ytd = pd.DataFrame(
        {
            "BL": ["LTL", "FTL"],
            "Jan 2026": [100.0, 500.0],
            "Feb 2026": [100.0, 500.0],
        }
    )
    colors = ytd_bl_color_map(ytd)
    assert colors["FTL"] == "#FDD402"
    assert colors["LTL"] == "#70AD47"
