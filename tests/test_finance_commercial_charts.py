"""Tests for Commercial Performance YTD chart."""

from __future__ import annotations

import pandas as pd

from services.finance_commercial_charts import build_commercial_ytd_grouped_bar_figure
from services.finance_quickbooks_commercial_ytd import COL_COMMERCIAL


def test_commercial_ytd_grouped_bar_sorts_descending_within_month() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Low", "High", "Mid"],
            "Jan 2026": [10_000.0, 300_000.0, 100_000.0],
        }
    )
    fig = build_commercial_ytd_grouped_bar_figure(
        ytd,
        year=2026,
        through_month=1,
    )
    assert fig is not None

    data_traces = [trace for trace in fig.data if not trace.showlegend]
    assert len(data_traces) == 3
    assert list(data_traces[0].y) == [300.0]
    assert list(data_traces[1].y) == [100.0]
    assert list(data_traces[2].y) == [10.0]

    legend_traces = [trace for trace in fig.data if trace.showlegend]
    assert len(legend_traces) == 3
    assert fig.layout.xaxis.type == "category"
    legend_colors = {trace.name: trace.marker.color for trace in legend_traces}
    assert len(set(legend_colors.values())) == 3


def test_commercial_ytd_grouped_bar_omits_growth_pct_on_analysis_month() -> None:
    ytd = pd.DataFrame(
        {
            COL_COMMERCIAL: ["Alice"],
            "Jan 2026": [100_000.0],
            "Feb 2026": [200_000.0],
        }
    )
    fig = build_commercial_ytd_grouped_bar_figure(
        ytd,
        year=2026,
        through_month=2,
    )
    assert fig is not None
    data_traces = [trace for trace in fig.data if not trace.showlegend]
    assert data_traces
    assert all("<br>" not in str(text) for text in data_traces[0].text)
