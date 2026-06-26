"""Gráficas de cotizaciones QuickApp (analytics)."""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from services.finance_quickapp_quotes_display import build_quotes_won_monthly_history

_WON_BAR_COLOR = "#FDD402"
_WON_LINE_COLOR = "#A9FD02"


def build_quotes_won_history_figure(df) -> go.Figure | None:
    """Barras: cotizaciones WON por mes; línea: valor total invoice WON."""
    history = build_quotes_won_monthly_history(df)
    if history.empty:
        return None

    labels = [str(row["period_label"]) for _, row in history.iterrows()]
    counts = [int(row["quote_count"]) for _, row in history.iterrows()]
    values_k = [
        float(row["quotation_total_invoice_value"]) / 1000.0
        for _, row in history.iterrows()
    ]

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            name="WON quotes",
            x=labels,
            y=counts,
            marker_color=_WON_BAR_COLOR,
            text=[str(value) for value in counts],
            textposition="outside",
            hovertemplate="Month: %{x}<br>WON quotes: %{y}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="WON value ($K)",
            x=labels,
            y=values_k,
            mode="lines+markers",
            line=dict(color=_WON_LINE_COLOR, width=2),
            marker=dict(color=_WON_LINE_COLOR, size=7),
            hovertemplate="Month: %{x}<br>WON value: $%{y:,.1f}K<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
        margin=dict(l=10, r=10, t=40, b=40),
        height=420,
        barmode="group",
    )
    fig.update_xaxes(title_text="", type="category")
    fig.update_yaxes(title_text="WON quotes", secondary_y=False)
    fig.update_yaxes(title_text="WON value USD ($K)", secondary_y=True)
    return fig
