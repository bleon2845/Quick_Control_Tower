"""Tests for YTD compliance history helpers."""

from __future__ import annotations

import pandas as pd

from services.finance_compliance_history import (
    build_ytd_executed_analysis_table,
    ytd_bl_color_map,
    ytd_executed_growth_table_for_display,
)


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
    assert table.loc[0, "Avg Growth %"] == 25.0
    assert table.loc[0, "Mar 2026"] == 200.0
    assert "Mar 2026 Δ%" not in table.columns
    assert "Mar 2026 Pace %" not in table.columns

    display = ytd_executed_growth_table_for_display(table)
    assert display.loc[0, "Feb 2026 Δ%"] == "+50.0%"
    assert display.loc[0, "Avg Growth %"] == "+25.0%"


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
