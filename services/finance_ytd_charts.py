"""Gráficas Monthly Accumulated (YTD): heatmap por BL y total mensual."""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import pandas as pd

from services.finance_compliance_history import ytd_heatmap_matrix, ytd_monthly_invoiced_totals

_BAR_COLOR = "#FDD402"
_HEATMAP_MIN_COLOR = "#CF2417"
_HEATMAP_MID_COLOR = "#FFEB3B"
_HEATMAP_MAX_COLOR = "#0FD614"
_HEATMAP_CURRENT_MONTH_COLOR = "#6B6B6B"
_TREND_LINE_COLOR = "#FFFFFF"
_COMPLIANCE_LINE_COLOR = "#A9FD02"

_HIST_Z_MIN = 0.12
_HIST_Z_MAX = 1.0
_ROW_COLORSCALE = [
    [0.0, _HEATMAP_CURRENT_MONTH_COLOR],
    [_HIST_Z_MIN - 0.001, _HEATMAP_CURRENT_MONTH_COLOR],
    [_HIST_Z_MIN, _HEATMAP_MIN_COLOR],
    [(_HIST_Z_MIN + _HIST_Z_MAX) / 2, _HEATMAP_MID_COLOR],
    [_HIST_Z_MAX, _HEATMAP_MAX_COLOR],
]


def _dark_chart_layout(
    *,
    title: str,
    height: int,
    legend_y: float = -0.18,
) -> dict:
    return dict(
        template="plotly_dark",
        title=dict(text=title, x=0.0, xanchor="left", y=0.98, yanchor="top"),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
        height=height,
        margin=dict(l=12, r=12, t=56, b=72),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=legend_y,
            x=0.0,
            xanchor="left",
            bgcolor="rgba(10,10,10,0.85)",
            bordercolor="rgba(255,255,255,0.12)",
            borderwidth=1,
        ),
    )


def _safe_pct(pct: object | None) -> float | None:
    if pct is None:
        return None
    if isinstance(pct, float) and pd.isna(pct):
        return None
    try:
        return float(pct)
    except (TypeError, ValueError):
        return None


def _format_cell_label(value: float, pct: float | None) -> str:
    safe_pct = _safe_pct(pct)
    if safe_pct is None:
        return f"{value:,.0f}"
    return f"{value:,.0f} ({safe_pct:.1f}%)"


def _linear_trend(values: list[float]) -> list[float]:
    if not values:
        return []
    if len(values) == 1:
        return [float(values[0])]
    xs = list(range(len(values)))
    mean_x = sum(xs) / len(xs)
    mean_y = sum(values) / len(values)
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return [mean_y] * len(values)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values, strict=True)) / denom
    intercept = mean_y - slope * mean_x
    return [slope * x + intercept for x in xs]


def _split_last_month(
    months: list[str],
    values: list,
) -> tuple[list[str], list, str | None, object | None]:
    """Separa meses/valores históricos del mes actual (última columna)."""
    if len(months) <= 1:
        return months, values, None, None
    return months[:-1], values[:-1], months[-1], values[-1]


def _heatmap_color_z(
    values: list[float],
    *,
    has_current_month: bool,
) -> list[float]:
    """Mapea montos a escala de color; el mes actual queda en 0 (gris)."""
    if not values:
        return []
    if has_current_month and len(values) > 1:
        hist_values = values[:-1]
        current_tail = [0.0]
    else:
        hist_values = values
        current_tail = []

    if not hist_values:
        return [0.0] * len(values)

    row_min = min(hist_values)
    row_max = max(hist_values)
    if row_max <= row_min:
        hist_z = [_HIST_Z_MIN + (_HIST_Z_MAX - _HIST_Z_MIN) / 2] * len(hist_values)
    else:
        hist_z = [
            _HIST_Z_MIN
            + (value - row_min) / (row_max - row_min) * (_HIST_Z_MAX - _HIST_Z_MIN)
            for value in hist_values
        ]
    return hist_z + current_tail


def build_ytd_bl_heatmap_figure(
    ytd: pd.DataFrame,
    *,
    ytd_pct: pd.DataFrame | None = None,
    title: str = "Invoiced by business line",
) -> go.Figure:
    """
    Heatmap por BL: rojo → amarillo → verde según valor (solo hasta mes anterior);
    mes actual en gris; etiquetas ``monto (% cumplimiento)``.
    """
    bl_labels, months, z_matrix, pct_matrix = ytd_heatmap_matrix(
        ytd,
        ytd_pct=ytd_pct,
    )
    if not bl_labels or not months:
        fig = go.Figure()
        fig.update_layout(**_dark_chart_layout(title=title, height=320))
        return fig

    _, _, current_month_label, _ = _split_last_month(months, months)
    has_current_month = current_month_label is not None

    fig = make_subplots(
        rows=len(bl_labels),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.008,
    )

    for row_idx, (bl, values, pcts) in enumerate(
        zip(bl_labels, z_matrix, pct_matrix, strict=True),
        start=1,
    ):
        color_z = _heatmap_color_z(values, has_current_month=has_current_month)
        text_labels = [
            _format_cell_label(float(value), _safe_pct(pct))
            for value, pct in zip(values, pcts, strict=True)
        ]
        fig.add_trace(
            go.Heatmap(
                z=[color_z],
                x=months,
                y=[bl],
                colorscale=_ROW_COLORSCALE,
                zmin=0.0,
                zmax=_HIST_Z_MAX,
                text=[text_labels],
                texttemplate="%{text}",
                textfont=dict(color="#F5F5F5", size=11),
                customdata=[[float(v) for v in values]],
                hovertemplate=(
                    f"<b>{bl}</b><br>"
                    "Month: %{x}<br>"
                    "Invoiced: %{customdata:,.0f}<extra></extra>"
                ),
                showscale=False,
                xgap=2,
                ygap=2,
            ),
            row=row_idx,
            col=1,
        )
        fig.update_yaxes(showticklabels=True, row=row_idx, col=1)

    row_height = max(340, 58 * len(bl_labels))
    layout = _dark_chart_layout(title=title, height=row_height)
    layout["showlegend"] = False
    fig.update_layout(**layout)
    fig.update_xaxes(
        categoryorder="array",
        categoryarray=months,
        title_text="",
        row=len(bl_labels),
        col=1,
    )
    for row_idx in range(1, len(bl_labels)):
        fig.update_xaxes(showticklabels=False, title_text="", row=row_idx, col=1)
    return fig


def build_ytd_monthly_total_bar_figure(
    ytd: pd.DataFrame,
    *,
    year: int | None = None,
    title: str = "Total invoiced by month",
) -> go.Figure:
    """Barras de total invoiced, línea de tendencia y % cumplimiento vs presupuesto."""
    totals = ytd_monthly_invoiced_totals(ytd, year=year)
    if totals.empty:
        fig = go.Figure()
        fig.update_layout(**_dark_chart_layout(title=title, height=360))
        return fig

    months = totals["Month"].tolist()
    amounts = totals["Total Invoiced"].tolist()
    compliance = totals["Compliance %"].tolist()

    hist_months, hist_amounts, _, _ = _split_last_month(months, amounts)
    _, hist_compliance, _, _ = _split_last_month(months, compliance)
    hist_trend = _linear_trend(hist_amounts)

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(
            name="Total invoiced",
            x=months,
            y=amounts,
            marker=dict(color=_BAR_COLOR),
            text=[f"{v:,.0f}" for v in amounts],
            textposition="outside",
            textfont=dict(color="#F5F5F5", size=11),
            hovertemplate="Month: %{x}<br>Total invoiced: %{y:,.0f}<extra></extra>",
        ),
        secondary_y=False,
    )
    if hist_months and hist_trend:
        fig.add_trace(
            go.Scatter(
                name="Trend",
                x=hist_months,
                y=hist_trend,
                mode="lines",
                line=dict(color=_TREND_LINE_COLOR, width=2, dash="dash"),
                hovertemplate="Month: %{x}<br>Trend: %{y:,.0f}<extra></extra>",
            ),
            secondary_y=False,
        )
    if hist_months and any(v is not None for v in hist_compliance):
        fig.add_trace(
            go.Scatter(
                name="Budget compliance %",
                x=hist_months,
                y=hist_compliance,
                mode="lines+markers+text",
                line=dict(color=_COMPLIANCE_LINE_COLOR, width=2),
                marker=dict(size=7),
                text=[
                    f"{v:.1f}%" if v is not None else ""
                    for v in hist_compliance
                ],
                textposition="top center",
                textfont=dict(color=_COMPLIANCE_LINE_COLOR, size=10),
                connectgaps=False,
                hovertemplate="Month: %{x}<br>Compliance: %{y:.1f}%<extra></extra>",
            ),
            secondary_y=True,
        )

    layout = _dark_chart_layout(title=title, height=420)
    layout["showlegend"] = False
    layout["xaxis"] = dict(
        title="Month",
        categoryorder="array",
        categoryarray=months,
    )
    fig.update_layout(**layout)
    fig.update_yaxes(title_text="USD (Invoiced)", secondary_y=False)
    fig.update_yaxes(title_text="Compliance %", secondary_y=True, rangemode="tozero")
    return fig
