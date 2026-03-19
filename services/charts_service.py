import pandas as pd
import plotly.express as px

# Colores corporativos
PRIMARY_YELLOW = "#FDD402"
DARK_BG = "#0B0B0B"
TEXT_COLOR = "#F5F5F5"
SECONDARY_COLOR = "#2A2A2A"

def build_planning_pie_chart(dataframe: pd.DataFrame):
    planning_summary = (
        dataframe["Planning"]
        .value_counts()
        .rename_axis("Planning")
        .reset_index(name="Orders")
    )

    color_map = {
        "Same Day": PRIMARY_YELLOW,
        "Next Day": "#4A4A4A"
    }

    fig = px.pie(
        planning_summary,
        names="Planning",
        values="Orders",
        hole=0.55,
        color="Planning",
        color_discrete_map=color_map,
    )

    fig.update_traces(
        textinfo="percent+label",
        marker=dict(line=dict(color=DARK_BG, width=2)),
        pull=[0.05 if val == "Same Day" else 0 for val in planning_summary["Planning"]],
    )

    fig.update_layout(
        title="Planning Distribution",
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        font=dict(color=TEXT_COLOR, size=14),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.2,
            xanchor="center",
            x=0.5,
        ),
        margin=dict(l=20, r=20, t=60, b=60),
    )

    return fig


def build_client_planning_stacked_bar(dataframe: pd.DataFrame):
    summary_df = (
        dataframe
        .groupby(["ClientShortName", "Planning"])
        .size()
        .reset_index(name="Orders")
    )

    color_map = {
        "Same Day": PRIMARY_YELLOW,
        "Next Day": "#4A4A4A"
    }

    fig = px.bar(
        summary_df,
        x="ClientShortName",
        y="Orders",
        color="Planning",
        color_discrete_map=color_map,
        barmode="stack",
        text_auto=True,
    )

    fig.update_layout(
        title="Orders by Client (Same Day vs Next Day)",
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        font=dict(color=TEXT_COLOR),
        xaxis_title="Client",
        yaxis_title="Orders",
        legend_title="Planning",
        margin=dict(l=20, r=20, t=60, b=40),
    )

    fig.update_traces(
        textposition="inside"
    )

    fig.update_xaxes(
        tickangle=-25,
        showgrid=False
    )

    fig.update_yaxes(
        gridcolor=SECONDARY_COLOR
    )

    return fig


def build_order_status_bar_chart(dataframe: pd.DataFrame):
    status_summary = (
        dataframe["Order Status"]
        .value_counts()
        .rename_axis("Order Status")
        .reset_index(name="Orders")
        .sort_values("Orders", ascending=True)
    )

    fig = px.bar(
        status_summary,
        x="Orders",
        y="Order Status",
        orientation="h",
        text="Orders",
        color_discrete_sequence=[PRIMARY_YELLOW],
    )

    fig.update_layout(
        title="Orders by Status",
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        font=dict(color=TEXT_COLOR),
        xaxis_title="Orders",
        yaxis_title="Order Status",
        margin=dict(l=20, r=20, t=60, b=40),
    )

    fig.update_traces(
        marker=dict(
            line=dict(color=DARK_BG, width=1)
        )
    )

    fig.update_xaxes(gridcolor=SECONDARY_COLOR)

    return fig