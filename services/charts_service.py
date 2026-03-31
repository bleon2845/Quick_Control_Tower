import pandas as pd
import plotly.express as px
import plotly.graph_objects as go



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

# Function to Chart of monthly OTIF efficiency metrics
def build_monthly_otif_efficiency_line_chart(df_monthly: pd.DataFrame):
    if df_monthly is None or df_monthly.empty:
        return None

    working_df = df_monthly.copy()

    required_columns = ["MONTH", "AVG_LINES_PER_ORDER", "AVG_UNITS_PER_ORDER"]
    missing_columns = [col for col in required_columns if col not in working_df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df["AVG_LINES_PER_ORDER"] = pd.to_numeric(
        working_df["AVG_LINES_PER_ORDER"],
        errors="coerce"
    ).fillna(0)

    working_df["AVG_UNITS_PER_ORDER"] = pd.to_numeric(
        working_df["AVG_UNITS_PER_ORDER"],
        errors="coerce"
    ).fillna(0)

    months = working_df["MONTH"].astype(str).tolist()
    avg_lines = working_df["AVG_LINES_PER_ORDER"].tolist()
    avg_units = working_df["AVG_UNITS_PER_ORDER"].tolist()

    fig = go.Figure()

    # Línea principal: líneas por orden
    fig.add_trace(
        go.Scatter(
            x=months,
            y=avg_lines,
            mode="lines+markers",
            name="Sku per order",
            line=dict(color="#FDD402", width=4),
            marker=dict(color="#FDD402", size=8),
            hovertemplate="<b>%{x}</b><br>Sku per order: %{y:.2f}<extra></extra>",
        )
    )

    # Línea secundaria: unidades por orden
    fig.add_trace(
        go.Scatter(
            x=months,
            y=avg_units,
            mode="lines+markers",
            name="Units per order",
            yaxis="y2",
            line=dict(color="#A3A3A3", width=3, dash="dot"),
            marker=dict(color="#A3A3A3", size=7),
            hovertemplate="<b>%{x}</b><br>Units per order: %{y:.2f}<extra></extra>",
        )
    )

    # Resaltar último punto de líneas por orden
    last_x = months[-1]
    last_lines = avg_lines[-1]
    last_units = avg_units[-1]

    fig.add_trace(
        go.Scatter(
            x=[last_x],
            y=[last_lines],
            mode="markers+text",
            name="Último líneas",
            marker=dict(color="#FDD402", size=14, line=dict(color="#FFFFFF", width=1)),
            text=[f"{last_lines:.2f}"],
            textposition="top center",
            textfont=dict(color="#FDD402", size=11),
            showlegend=False,
            hoverinfo="skip",
        )
    )

    # Resaltar último punto de unidades por orden
    fig.add_trace(
        go.Scatter(
            x=[last_x],
            y=[last_units],
            mode="markers+text",
            name="Último unidades",
            yaxis="y2",
            marker=dict(color="#A3A3A3", size=13, line=dict(color="#FFFFFF", width=1)),
            text=[f"{last_units:.2f}"],
            textposition="bottom center",
            textfont=dict(color="#D9D9D9", size=11),
            showlegend=False,
            hoverinfo="skip",
        )
    )

    # Tendencia automática de la línea principal
    trend_text = "Sin variación"
    trend_color = "#A3A3A3"

    if len(avg_lines) >= 2:
        if avg_lines[-1] > avg_lines[-2]:
            trend_text = "↑ Incremento de complejidad"
            trend_color = "#F59E0B"
        elif avg_lines[-1] < avg_lines[-2]:
            trend_text = "↓ Mejora de eficiencia"
            trend_color = "#22C55E"

    fig.update_layout(
        title=dict(
            text="(Sku & Units Complexity)",
            font=dict(color="#F5F5F5", size=20),
            x=0.02,
            xanchor="left",
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        margin=dict(l=30, r=30, t=70, b=45),
        hovermode="x unified",
        legend=dict(
            orientation="h",
            y=1.12,
            x=0.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(color="#F5F5F5", size=11),
        ),
        xaxis=dict(
            title="Mes",
            showgrid=False,
            linecolor="rgba(255,255,255,0.15)",
            tickfont=dict(color="#F5F5F5"),
            title_font=dict(color="#F5F5F5"),
        ),
        yaxis=dict(
            title="Average Sku per Order",
            gridcolor="rgba(253, 212, 2, 0.08)",
            zeroline=False,
            tickfont=dict(color="#F5F5F5"),
            title_font=dict(color="#FDD402"),
        ),
        yaxis2=dict(
            title="Average Units per Order",
            overlaying="y",
            side="right",
            showgrid=False,
            zeroline=False,
            tickfont=dict(color="#D9D9D9"),
            title_font=dict(color="#A3A3A3"),
        ),
        annotations=[
            dict(
                x=0.99,
                y=1.18,
                xref="paper",
                yref="paper",
                text=trend_text,
                showarrow=False,
                font=dict(color=trend_color, size=12),
                bgcolor="rgba(255,255,255,0.03)",
                bordercolor="rgba(255,255,255,0.06)",
                borderwidth=1,
                borderpad=6,
            )
        ],
    )

    return fig

# Function to Chart of monthly lead time efficiency metrics
def build_lead_time_efficiency_chart(df_monthly: pd.DataFrame):
    if df_monthly is None or df_monthly.empty:
        return None

    fig = go.Figure()

    # 🎯 Picking → Amarillo corporativo
    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["AVG_PICKING"],
            mode="lines+markers",
            name="Picking",
            line=dict(color="#FDD402", width=4),
            marker=dict(size=8),
        )
    )

    # 🎯 Stage → Naranja (cuello de botella típico)
    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["AVG_STAGE"],
            mode="lines+markers",
            name="Stage",
            line=dict(color="#F59E0B", width=3),
            marker=dict(size=7),
        )
    )

    # 🎯 Lead Time → Gris corporativo
    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["AVG_LEAD_TIME"],
            mode="lines+markers",
            name="Lead Time Total",
            line=dict(color="#A3A3A3", width=3, dash="dot"),
            marker=dict(size=6),
        )
    )

    # 📈 Trend automático (sobre Lead Time)
    trend_text = "Sin cambio"
    trend_color = "#A3A3A3"

    if len(df_monthly) >= 2:
        if df_monthly["AVG_LEAD_TIME"].iloc[-1] < df_monthly["AVG_LEAD_TIME"].iloc[-2]:
            trend_text = "↓ Mejora en Lead Time"
            trend_color = "#22C55E"
        elif df_monthly["AVG_LEAD_TIME"].iloc[-1] > df_monthly["AVG_LEAD_TIME"].iloc[-2]:
            trend_text = "↑ Deterioro en Lead Time"
            trend_color = "#EF4444"

    fig.update_layout(
        title=dict(
            text="Operational Time Efficiency",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=70, b=40),
        legend=dict(orientation="h", y=1.1),
        xaxis=dict(showgrid=False),
        yaxis=dict(
            title="Días",
            gridcolor="rgba(253,212,2,0.08)"
        ),
        annotations=[
            dict(
                x=0.99,
                y=1.15,
                xref="paper",
                yref="paper",
                text=trend_text,
                showarrow=False,
                font=dict(color=trend_color, size=12)
            )
        ]
    )

    return fig
