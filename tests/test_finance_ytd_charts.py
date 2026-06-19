"""Tests for YTD heatmap and monthly total bar charts."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_bl_lines import INCOME_ROWS
from services.finance_compliance_history import (
    YTD_BL_COLORS,
    ytd_bl_colors_for_palette,
    ytd_heatmap_matrix,
    ytd_monthly_invoiced_totals,
    ytd_month_order,
)
from services.finance_ytd_charts import (
    _format_cell_label,
    _linear_trend,
    build_ytd_bl_heatmap_figure,
    build_ytd_monthly_total_bar_figure,
)


def _sample_ytd() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "BL": list(INCOME_ROWS),
            "Jan 2026": [100.0, 200.0, 50.0, 80.0, 120.0, 30.0],
            "Feb 2026": [110.0, 180.0, 60.0, 90.0, 140.0, 40.0],
            "Mar 2026": [120.0, 220.0, 55.0, 100.0, 130.0, 35.0],
        }
    )


def _sample_ytd_pct() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "BL": list(INCOME_ROWS),
            "Jan 2026": [10.0, 20.0, 5.0, 8.0, 12.0, 3.0],
            "Feb 2026": [11.0, 18.0, 6.0, 9.0, 14.0, 4.0],
            "Mar 2026": [12.0, 22.0, 5.5, 10.0, 13.0, 3.5],
        }
    )


def test_ytd_bl_colors_palette_b() -> None:
    colors = ytd_bl_colors_for_palette(YTD_BL_COLORS)
    assert colors["TRANSFER"] == "#F9A825"
    assert colors["WH QUICK"] == "#2E7D32"


def test_ytd_monthly_invoiced_totals_sums_rows() -> None:
    ytd = _sample_ytd()
    totals = ytd_monthly_invoiced_totals(ytd)
    assert list(totals["Month"]) == ytd_month_order(ytd)
    assert totals.loc[0, "Total Invoiced"] == 580.0
    assert totals.loc[2, "Total Invoiced"] == 660.0
    assert "Compliance %" in totals.columns


def test_format_cell_label_includes_pct() -> None:
    assert _format_cell_label(1000.0, 45.5) == "1,000 (45.5%)"
    assert _format_cell_label(1000.0, None) == "1,000"


def test_linear_trend_slopes_upward() -> None:
    trend = _linear_trend([100.0, 200.0, 300.0])
    assert trend[0] < trend[-1]


def test_ytd_heatmap_matrix_includes_pct() -> None:
    ytd = _sample_ytd()
    pct = _sample_ytd_pct()
    bl_labels, months, z_matrix, pct_matrix = ytd_heatmap_matrix(ytd, ytd_pct=pct)
    assert len(bl_labels) == len(INCOME_ROWS)
    assert pct_matrix[0][0] == 10.0


plotly = pytest.importorskip("plotly")


def test_build_ytd_bl_heatmap_figure_red_yellow_green_scale() -> None:
    fig = build_ytd_bl_heatmap_figure(_sample_ytd(), ytd_pct=_sample_ytd_pct())
    assert len(fig.data) == len(INCOME_ROWS)
    assert fig.data[0].colorscale[0][1] == "#6B6B6B"
    assert fig.data[0].colorscale[2][1] == "#CF2417"
    assert fig.data[0].colorscale[-1][1] == "#0FD614"
    assert fig.data[0].textfont.color == "#1A1A1A"
    current_month_annotations = [
        ann
        for ann in fig.layout.annotations
        if ann.font.color == "#FFFFFF"
    ]
    assert len(current_month_annotations) == len(INCOME_ROWS)


def test_build_ytd_monthly_total_bar_figure_has_trend_and_compliance() -> None:
    fig = build_ytd_monthly_total_bar_figure(_sample_ytd(), year=2026)
    trace_types = [trace.type for trace in fig.data]
    assert "bar" in trace_types
    assert trace_types.count("scatter") == 2
    bar_trace = next(trace for trace in fig.data if trace.type == "bar")
    assert bar_trace.textposition == "inside"
    assert bar_trace.insidetextanchor == "start"


def test_build_ytd_monthly_total_bar_figure_analysis_month_only_forecast() -> None:
    fig = build_ytd_monthly_total_bar_figure(
        _sample_ytd(),
        year=2026,
        analysis_month=3,
        analysis_closing_forecast=900.0,
        analysis_compliance_forecast_pct=95.0,
    )
    bar_traces = [trace for trace in fig.data if trace.type == "bar"]
    main_bar = next(trace for trace in bar_traces if trace.name == "Monthly total")
    assert main_bar.y[2] == 900.0
    assert main_bar.marker.color[2] == "#A5A5A5"
    assert main_bar.y[0] == 580.0
