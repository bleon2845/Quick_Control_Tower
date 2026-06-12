"""Gráfica Commercial Performance YTD (barras agrupadas por BDM)."""

from __future__ import annotations

import calendar

import plotly.graph_objects as go

import pandas as pd

from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    commercial_ytd_long_for_grouped_chart,
    commercial_ytd_mom_pct_by_bdm,
)

_COMMERCIAL_PALETTE = (
    "#5B9BD5",
    "#70AD47",
    "#FDD402",
    "#ED7D31",
    "#A5A5A5",
    "#4472C4",
    "#264478",
    "#9E480E",
)


def _commercial_chart_palette(count: int) -> list[str]:
    if count <= len(_COMMERCIAL_PALETTE):
        return list(_COMMERCIAL_PALETTE[:count])
    return [_COMMERCIAL_PALETTE[idx % len(_COMMERCIAL_PALETTE)] for idx in range(count)]


def build_commercial_ytd_grouped_bar_figure(
    ytd: pd.DataFrame,
    *,
    year: int,
    through_month: int,
    for_print: bool = False,
) -> go.Figure | None:
    """Barras agrupadas por BDM y mes (misma lógica que ``Finances.py``)."""
    if ytd.empty:
        return None

    bdms = list(ytd[COL_COMMERCIAL].astype(str))
    long_df = commercial_ytd_long_for_grouped_chart(ytd, year=year)
    month_order = [calendar.month_abbr[m] for m in range(1, through_month + 1)]
    last_month_idx = through_month - 1
    last_month_mom = commercial_ytd_mom_pct_by_bdm(
        ytd,
        month_index=last_month_idx,
    )
    palette = _commercial_chart_palette(len(bdms))

    fig = go.Figure()
    for idx, bdm in enumerate(bdms):
        subset = long_df[long_df[COL_COMMERCIAL] == bdm].sort_values("MonthOrder")
        amounts_k = subset["Amount"] / 1000.0
        bar_text: list[str | None] = []
        for month_idx, amount_k in enumerate(amounts_k):
            if month_idx != last_month_idx:
                bar_text.append(f"{amount_k:,.1f}K")
                continue
            pct = last_month_mom.get(str(bdm))
            if pct is None:
                bar_text.append(f"{amount_k:,.1f}K")
            else:
                bar_text.append(f"{amount_k:,.1f}K<br>{pct:+.1f}%")

        fig.add_trace(
            go.Bar(
                name=str(bdm),
                x=subset["Month"],
                y=amounts_k,
                marker=dict(color=palette[idx % len(palette)]),
                text=bar_text,
                textposition="outside",
                hovertemplate=(
                    "<b>%{fullData.name}</b><br>"
                    "Month: %{x}<br>"
                    "Sales: $%{y:,.1f}K<extra></extra>"
                ),
            )
        )

    if for_print:
        fig.update_layout(
            barmode="group",
            paper_bgcolor="white",
            plot_bgcolor="white",
            font=dict(color="#1A1A1A", size=10),
            xaxis=dict(
                title="",
                categoryorder="array",
                categoryarray=month_order,
            ),
            yaxis=dict(title="Thousands USD ($K)"),
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.25,
                x=0,
                xanchor="left",
            ),
            margin=dict(l=40, r=20, t=30, b=100),
            height=420,
            width=1000,
        )
    else:
        fig.update_layout(
            template="plotly_dark",
            barmode="group",
            paper_bgcolor="#0A0A0A",
            plot_bgcolor="#111111",
            font=dict(color="#F5F5F5"),
            xaxis=dict(
                title="",
                categoryorder="array",
                categoryarray=month_order,
            ),
            yaxis=dict(title="Miles USD ($K)"),
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.22,
                x=0,
                xanchor="left",
                bgcolor="rgba(10,10,10,0.85)",
            ),
            margin=dict(l=10, r=10, t=30, b=90),
            height=440,
        )
    return fig
