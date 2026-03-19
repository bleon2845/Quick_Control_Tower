import pandas as pd
import plotly.express as px


def build_planning_pie_chart(dataframe: pd.DataFrame):
    planning_summary = (
        dataframe["Planning"]
        .value_counts()
        .rename_axis("Planning")
        .reset_index(name="Orders")
    )

    fig = px.pie(
        planning_summary,
        names="Planning",
        values="Orders",
        hole=0.5,
    )

    fig.update_traces(
        textinfo="percent+label",
        marker=dict(line=dict(color="#111111", width=2)),
    )

    fig.update_layout(
        title="Planning Participation",
        paper_bgcolor="#111111",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
    )

    return fig


def build_client_planning_stacked_bar(dataframe: pd.DataFrame):
    summary_df = (
        dataframe
        .groupby(["ClientShortName", "Planning"])
        .size()
        .reset_index(name="Orders")
    )

    fig = px.bar(
        summary_df,
        x="ClientShortName",
        y="Orders",
        color="Planning",
        barmode="stack",
        text_auto=True,
    )

    fig.update_layout(
        title="Orders by Client and Planning",
        paper_bgcolor="#111111",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
    )

    return fig


def build_order_status_bar_chart(dataframe: pd.DataFrame):
    status_summary = (
        dataframe["Order Status"]
        .value_counts()
        .rename_axis("Order Status")
        .reset_index(name="Orders")
    )

    fig = px.bar(
        status_summary,
        x="Orders",
        y="Order Status",
        orientation="h",
        text="Orders",
    )

    fig.update_layout(
        title="Orders by Status",
        paper_bgcolor="#111111",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
    )

    return fig