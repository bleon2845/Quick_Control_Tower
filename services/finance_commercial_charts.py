"""Gráfica Commercial Performance YTD (barras agrupadas por BDM)."""

from __future__ import annotations

import calendar

import plotly.graph_objects as go

import pandas as pd

from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    commercial_bdm_card_metrics,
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


def _commercial_bdm_color_map(bdms: pd.Index | list[str]) -> dict[str, str]:
    """Color fijo y distinto por BDM (independiente de tarjetas verde/amarillo/rojo)."""
    labels = [str(bdm) for bdm in bdms]
    palette = _commercial_chart_palette(len(labels))
    return {label: palette[idx] for idx, label in enumerate(labels)}


def _month_bar_text(
    *,
    bdm: str,
    month_idx: int,
    last_month_idx: int,
    amount_k: float,
    last_month_mom: dict[str, float | None],
) -> str:
    if month_idx != last_month_idx:
        return f"{amount_k:,.1f}K"
    pct = last_month_mom.get(bdm)
    if pct is None:
        return f"{amount_k:,.1f}K"
    return f"{amount_k:,.1f}K<br>{pct:+.1f}%"


def build_commercial_ytd_grouped_bar_figure(
    ytd: pd.DataFrame,
    *,
    year: int,
    through_month: int,
) -> go.Figure | None:
    """Barras agrupadas por mes; dentro de cada mes van de mayor a menor monto."""
    if ytd.empty:
        return None

    card_metrics = commercial_bdm_card_metrics(ytd, through_month=through_month)
    bdm_colors = _commercial_bdm_color_map(card_metrics.index)
    long_df = commercial_ytd_long_for_grouped_chart(ytd, year=year)
    month_order = [calendar.month_abbr[m] for m in range(1, through_month + 1)]
    last_month_idx = through_month - 1
    last_month_mom = commercial_ytd_mom_pct_by_bdm(
        ytd,
        month_index=last_month_idx,
    )
    max_rank = int(long_df[COL_COMMERCIAL].nunique())

    fig = go.Figure()
    for rank in range(max_rank):
        xs: list[str] = []
        ys: list[float] = []
        colors: list[str] = []
        bar_text: list[str] = []
        customdata: list[str] = []
        for month_idx, month_label in enumerate(month_order, start=1):
            month_rows = long_df[long_df["Month"] == month_label].sort_values(
                "Amount",
                ascending=False,
            )
            if rank >= len(month_rows):
                continue
            row = month_rows.iloc[rank]
            bdm = str(row[COL_COMMERCIAL])
            amount_k = float(row["Amount"]) / 1000.0
            xs.append(month_label)
            ys.append(amount_k)
            colors.append(bdm_colors.get(bdm, "#A5A5A5"))
            customdata.append(bdm)
            bar_text.append(
                _month_bar_text(
                    bdm=bdm,
                    month_idx=month_idx - 1,
                    last_month_idx=last_month_idx,
                    amount_k=amount_k,
                    last_month_mom=last_month_mom,
                )
            )

        if not xs:
            continue

        fig.add_trace(
            go.Bar(
                x=xs,
                y=ys,
                marker=dict(color=colors),
                text=bar_text,
                textposition="outside",
                customdata=customdata,
                showlegend=False,
                hovertemplate=(
                    "<b>%{customdata}</b><br>"
                    "Month: %{x}<br>"
                    "Sales: $%{y:,.1f}K<extra></extra>"
                ),
            )
        )

    for bdm in card_metrics.index:
        subset = long_df[long_df[COL_COMMERCIAL] == bdm].sort_values("MonthOrder")
        amounts_k = subset["Amount"] / 1000.0
        fig.add_trace(
            go.Bar(
                name=str(bdm),
                x=subset["Month"],
                y=amounts_k,
                marker=dict(color=bdm_colors[str(bdm)]),
                visible="legendonly",
                showlegend=True,
                hovertemplate=(
                    "<b>%{fullData.name}</b><br>"
                    "Month: %{x}<br>"
                    "Sales: $%{y:,.1f}K<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        template="plotly_dark",
        barmode="group",
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
        xaxis=dict(
            title="",
            type="category",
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
