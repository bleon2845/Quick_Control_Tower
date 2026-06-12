"""Gráficas Monthly Accumulated (YTD): heatmap por BL y total mensual."""

from __future__ import annotations

import calendar

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import pandas as pd

from services.finance_compliance_history import ytd_heatmap_matrix, ytd_monthly_invoiced_totals

_BAR_COLOR = "#FDD402"
_FORECAST_BAR_COLOR = "#A5A5A5"
_HEATMAP_TEXT_COLOR = "#1A1A1A"
_BAR_VALUE_TEXT_COLOR = "#1A1A1A"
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
        title=dict(
            text=title,
            x=0.0,
            xanchor="left",
            y=0.98,
            yanchor="top",
            font=dict(size=16, color="#F5F5F5"),
        ),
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
                textfont=dict(color=_HEATMAP_TEXT_COLOR, size=11),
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


def build_ytd_bl_heatmap_export_figure(
    ytd: pd.DataFrame,
    *,
    ytd_pct: pd.DataFrame | None = None,
    title: str = "Invoiced by business line",
) -> go.Figure:
    """
    Variante de ``build_ytd_bl_heatmap_figure`` con un solo trace ``Heatmap``
    (sin subplots por BL) para que Kaleido la exporte a PNG rápido y sin colgarse.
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

    color_rows: list[list[float]] = []
    text_rows: list[list[str]] = []
    for values, pcts in zip(z_matrix, pct_matrix, strict=True):
        color_rows.append(
            _heatmap_color_z(values, has_current_month=has_current_month)
        )
        text_rows.append(
            [
                _format_cell_label(float(value), _safe_pct(pct))
                for value, pct in zip(values, pcts, strict=True)
            ]
        )

    fig = go.Figure(
        go.Heatmap(
            z=color_rows,
            x=months,
            y=bl_labels,
            colorscale=_ROW_COLORSCALE,
            zmin=0.0,
            zmax=_HIST_Z_MAX,
            text=text_rows,
            texttemplate="%{text}",
            textfont=dict(color=_HEATMAP_TEXT_COLOR, size=11),
            showscale=False,
            xgap=2,
            ygap=2,
            hoverinfo="skip",
        )
    )

    row_height = max(340, 58 * len(bl_labels))
    layout = _dark_chart_layout(title=title, height=row_height)
    layout["showlegend"] = False
    fig.update_layout(**layout)
    fig.update_xaxes(categoryorder="array", categoryarray=months, title_text="")
    fig.update_yaxes(autorange="reversed", title_text="")
    return fig


def _analysis_month_label(*, year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


def build_ytd_monthly_total_bar_figure(
    ytd: pd.DataFrame,
    *,
    year: int | None = None,
    analysis_month: int | None = None,
    analysis_closing_forecast: float | None = None,
    analysis_compliance_forecast_pct: float | None = None,
    title: str = "Total invoiced by month",
) -> go.Figure:
    """
    Barras de total invoiced (meses históricos), tendencia y % cumplimiento.

    En el mes de análisis: solo barra Closing forecast (gris) y línea con
    % Compliance forecast.
    """
    totals = ytd_monthly_invoiced_totals(ytd, year=year)
    if totals.empty:
        fig = go.Figure()
        fig.update_layout(**_dark_chart_layout(title=title, height=360))
        return fig

    months = totals["Month"].tolist()
    amounts = totals["Total Invoiced"].tolist()
    compliance = totals["Compliance %"].tolist()

    analysis_label = (
        _analysis_month_label(year=int(year), month=int(analysis_month))
        if year is not None and analysis_month is not None
        else None
    )
    use_analysis_overlay = (
        analysis_label is not None
        and analysis_label in months
        and analysis_closing_forecast is not None
        and analysis_compliance_forecast_pct is not None
    )

    invoiced_vals: list[float | None] = []
    forecast_vals: list[float | None] = []
    compliance_line: list[float | None] = []

    for month_label, amount, compliance_pct in zip(
        months,
        amounts,
        compliance,
        strict=True,
    ):
        if use_analysis_overlay and month_label == analysis_label:
            invoiced_vals.append(None)
            forecast_vals.append(float(analysis_closing_forecast or 0))
            compliance_line.append(float(analysis_compliance_forecast_pct))
        else:
            invoiced_vals.append(float(amount or 0))
            forecast_vals.append(None)
            compliance_line.append(compliance_pct)

    bar_values: list[float] = []
    bar_colors: list[str] = []
    bar_text: list[str] = []
    for inv_val, fc_val in zip(invoiced_vals, forecast_vals, strict=True):
        if fc_val is not None:
            amount = float(fc_val)
            bar_colors.append(_FORECAST_BAR_COLOR)
        else:
            amount = float(inv_val or 0)
            bar_colors.append(_BAR_COLOR)
        bar_values.append(amount)
        bar_text.append(f"{amount:,.0f}" if amount else "")

    trend_values = _linear_trend(bar_values)

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(
            name="Monthly total",
            x=months,
            y=bar_values,
            marker=dict(color=bar_colors),
            text=bar_text,
            textposition="inside",
            insidetextanchor="start",
            textfont=dict(color=_BAR_VALUE_TEXT_COLOR, size=10),
            hovertemplate="Month: %{x}<br>Amount: %{y:,.0f}<extra></extra>",
            showlegend=False,
        ),
        secondary_y=False,
    )
    if use_analysis_overlay:
        fig.add_trace(
            go.Bar(
                name="Total invoiced",
                x=[months[0]],
                y=[None],
                marker=dict(color=_BAR_COLOR),
                showlegend=True,
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Bar(
                name="Closing forecast",
                x=[months[0]],
                y=[None],
                marker=dict(color=_FORECAST_BAR_COLOR),
                showlegend=True,
            ),
            secondary_y=False,
        )
    if trend_values:
        fig.add_trace(
            go.Scatter(
                name="Trend",
                x=months,
                y=trend_values,
                mode="lines",
                line=dict(color=_TREND_LINE_COLOR, width=2, dash="dash"),
                hovertemplate="Month: %{x}<br>Trend: %{y:,.0f}<extra></extra>",
            ),
            secondary_y=False,
        )
    if any(v is not None for v in compliance_line):
        fig.add_trace(
            go.Scatter(
                name=(
                    "% Compl. forecast"
                    if use_analysis_overlay
                    else "Budget compl. %"
                ),
                x=months,
                y=compliance_line,
                mode="lines+markers+text",
                line=dict(color=_COMPLIANCE_LINE_COLOR, width=2),
                marker=dict(size=7),
                text=[
                    f"{v:.1f}%" if v is not None else ""
                    for v in compliance_line
                ],
                textposition="top center",
                textfont=dict(color=_COMPLIANCE_LINE_COLOR, size=10),
                connectgaps=False,
                hovertemplate="Month: %{x}<br>Compliance: %{y:.1f}%<extra></extra>",
            ),
            secondary_y=True,
        )

    layout = _dark_chart_layout(title=title, height=420, legend_y=-0.28)
    layout["bargap"] = 0.22
    layout["barmode"] = "relative"
    layout["showlegend"] = use_analysis_overlay
    layout["xaxis"] = dict(
        title="Month",
        categoryorder="array",
        categoryarray=months,
    )
    fig.update_layout(**layout)
    fig.update_yaxes(title_text="USD", secondary_y=False)
    fig.update_yaxes(title_text="Compliance %", secondary_y=True, rangemode="tozero")
    return fig
