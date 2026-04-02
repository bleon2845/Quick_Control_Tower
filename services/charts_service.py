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
            text="Sku & Units Complexity",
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

def build_volume_trend_chart(df_volume: pd.DataFrame, period_label: str = "day"):
    if df_volume is None or df_volume.empty:
        return None

    fig = go.Figure()

    # Métrica principal
    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["UNITS"],
            mode="lines+markers",
            name="Units",
            line=dict(color="#FDD402", width=4),
            marker=dict(size=8),
            hovertemplate="<b>%{x}</b><br>Units: %{y:,}<extra></extra>",
        )
    )

    # Órdenes
    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["ORDERS"],
            mode="lines+markers",
            name="Orders",
            line=dict(color="#A3A3A3", width=3),
            marker=dict(size=7),
            hovertemplate="<b>%{x}</b><br>Orders: %{y:,}<extra></extra>",
            yaxis="y2",
        )
    )

    # Líneas
    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["SKUS"],
            mode="lines+markers",
            name="Lines",
            line=dict(color="#F59E0B", width=3, dash="dot"),
            marker=dict(size=7),
            hovertemplate="<b>%{x}</b><br>Lines: %{y:,}<extra></extra>",
            yaxis="y2",
        )
    )

    # Pallets
    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["PALLETS"],
            mode="lines+markers",
            name="Pallets",
            line=dict(color="#22C55E", width=3, dash="dash"),
            marker=dict(size=7),
            hovertemplate="<b>%{x}</b><br>Pallets: %{y:,}<extra></extra>",
            yaxis="y2",
        )
    )

    title_map = {
        "day": "Daily Volume Trend",
        "week": "Weekly Volume Trend",
        "month": "Monthly Volume Trend",
        "Day": "Daily Volume Trend",
        "Week": "Weekly Volume Trend",
        "Month": "Monthly Volume Trend",
    }

    fig.update_layout(
        title=dict(
            text=title_map.get(period_label, "Volume Trend"),
            x=0.02,
            font=dict(color="#F5F5F5", size=20),
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=70, b=40),
        legend=dict(
            orientation="h",
            y=1.12,
            x=0,
            bgcolor="rgba(0,0,0,0)"
        ),
        xaxis=dict(
            title="Period",
            showgrid=False,
            linecolor="rgba(255,255,255,0.15)"
        ),
        yaxis=dict(
            title="Units",
            gridcolor="rgba(253,212,2,0.08)",
            zeroline=False,
            title_font=dict(color="#FDD402"),
        ),
        yaxis2=dict(
            title="Orders / Lines / Pallets",
            overlaying="y",
            side="right",
            showgrid=False,
            zeroline=False,
            title_font=dict(color="#D9D9D9"),
        ),
    )

    return fig

def build_workload_heatmap(df_heatmap: pd.DataFrame, metric: str = "UNITS"):
    if df_heatmap is None or df_heatmap.empty:
        return None

    required_columns = ["YEAR_WEEK", "WEEKDAY", metric]
    missing_columns = [col for col in required_columns if col not in df_heatmap.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

    heatmap_df = df_heatmap.copy()
    heatmap_df["WEEKDAY"] = pd.Categorical(
        heatmap_df["WEEKDAY"],
        categories=weekday_order,
        ordered=True
    )

    pivot_df = (
        heatmap_df
        .pivot_table(
            index="YEAR_WEEK",
            columns="WEEKDAY",
            values=metric,
            aggfunc="sum",
            fill_value=0
        )
        .reindex(columns=weekday_order)
    )

    fig = px.imshow(
        pivot_df,
        text_auto=True,
        aspect="auto",
        color_continuous_scale=[
            [0.0, "#111111"],
            [0.2, "#2A2A2A"],
            [0.5, "#6B5E00"],
            [0.8, "#B89B00"],
            [1.0, "#FDD402"],
        ]
    )

    fig.update_layout(
        title=dict(
            text=f"Heatmap — {metric}",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        margin=dict(l=30, r=30, t=70, b=40),
        coloraxis_colorbar=dict(
            title=metric,
            tickfont=dict(color="#F5F5F5"),
            title_font=dict(color="#F5F5F5")
        )
    )

    fig.update_xaxes(title="Week Day", side="top", showgrid=False)
    fig.update_yaxes(title="Week", showgrid=False)

    return fig

def build_ontime_complexity_chart(df_summary: pd.DataFrame):
    if df_summary is None or df_summary.empty:
        return None

    required_columns = ["ONTIME", "AVG_LINES", "AVG_UNITS"]
    missing_columns = [col for col in required_columns if col not in df_summary.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df_summary.copy()

    working_df["AVG_LINES"] = pd.to_numeric(working_df["AVG_LINES"], errors="coerce").fillna(0)
    working_df["AVG_UNITS"] = pd.to_numeric(working_df["AVG_UNITS"], errors="coerce").fillna(0)

    # Orden lógico
    order = ["Cumple", "Incumple"]
    working_df["ONTIME"] = pd.Categorical(working_df["ONTIME"], categories=order, ordered=True)
    working_df = working_df.sort_values("ONTIME")

    fig = go.Figure()

    # Líneas (métrica principal)
    fig.add_trace(
        go.Scatter(
            x=working_df["ONTIME"],
            y=working_df["AVG_LINES"],
            mode="lines+markers+text",
            name="Líneas por orden",
            line=dict(color="#FDD402", width=4),
            marker=dict(size=10),
            text=working_df["AVG_LINES"].round(2),
            textposition="top center",
        )
    )

    # Unidades (secundario)
    fig.add_trace(
        go.Scatter(
            x=working_df["ONTIME"],
            y=working_df["AVG_UNITS"],
            mode="lines+markers+text",
            name="Unidades por orden",
            yaxis="y2",
            line=dict(color="#A3A3A3", width=3, dash="dot"),
            marker=dict(size=9),
            text=working_df["AVG_UNITS"].round(0),
            textposition="bottom center",
        )
    )

    # 🎯 Mensaje ejecutivo
    trend_text = "Complejidad similar entre Cumple e Incumple"
    trend_color = "#A3A3A3"

    try:
        cumple_lines = working_df.loc[working_df["ONTIME"] == "Cumple", "AVG_LINES"].iloc[0]
        incumple_lines = working_df.loc[working_df["ONTIME"] == "Incumple", "AVG_LINES"].iloc[0]

        cumple_units = working_df.loc[working_df["ONTIME"] == "Cumple", "AVG_UNITS"].iloc[0]
        incumple_units = working_df.loc[working_df["ONTIME"] == "Incumple", "AVG_UNITS"].iloc[0]

        if incumple_lines > cumple_lines and incumple_units > cumple_units:
            trend_text = "↑ Incumple = mayor complejidad (líneas + unidades)"
            trend_color = "#EF4444"
        elif incumple_lines > cumple_lines:
            trend_text = "↑ Incumple = mayor complejidad en líneas"
            trend_color = "#F59E0B"
        elif incumple_lines < cumple_lines:
            trend_text = "↓ Cumple maneja mayor complejidad"
            trend_color = "#22C55E"

    except:
        pass

    fig.update_layout(
        title=dict(
            text="Cumple vs Incumple",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=80, b=40),
        legend=dict(orientation="h", y=1.1),

        xaxis=dict(title="Estado", showgrid=False),

        yaxis=dict(
            title="Promedio líneas",
            gridcolor="rgba(253,212,2,0.08)",
            title_font=dict(color="#FDD402"),
        ),

        yaxis2=dict(
            title="Promedio unidades",
            overlaying="y",
            side="right",
            showgrid=False,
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
        ]
    )

    return fig

def build_monthly_receiving_status_chart(df_monthly: pd.DataFrame):
    if df_monthly is None or df_monthly.empty:
        return None

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=df_monthly["MONTH"],
            y=df_monthly["RECEIVED_UNITS"],
            name="Received Units",
            marker_color="#FDD402"
        )
    )

    fig.add_trace(
        go.Bar(
            x=df_monthly["MONTH"],
            y=df_monthly["PENDING_UNITS"],
            name="Pending Units",
            marker_color="#A3A3A3"
        )
    )

    fig.update_layout(
        title="Monthly Inbound — Received vs Pending",
        barmode="stack",
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5")
    )

    return fig

def build_asn_volume_trend_chart(df_volume: pd.DataFrame, period_label: str = "day"):
    if df_volume is None or df_volume.empty:
        return None

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["UNITS"],
            mode="lines+markers",
            name="Units",
            line=dict(color="#FDD402", width=4),
            marker=dict(size=8)
        )
    )

    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["ORDERS"],
            mode="lines+markers",
            name="Orders",
            line=dict(color="#A3A3A3", width=3),
            marker=dict(size=7)
        )
    )

    fig.add_trace(
        go.Scatter(
            x=df_volume["PERIOD"],
            y=df_volume["LINES"],
            mode="lines+markers",
            name="Lines",
            line=dict(color="#F59E0B", width=3, dash="dot"),
            marker=dict(size=7)
        )
    )

    fig.update_layout(
        title=f"ASN Volume Trend — {period_label.title()}",
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified"
    )

    return fig

def build_monthly_receiving_complexity_chart(df_monthly: pd.DataFrame):
    if df_monthly is None or df_monthly.empty:
        return None

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["AVG_LINES_PER_ORDER"],
            mode="lines+markers+text",
            name="Líneas por orden",
            line=dict(color="#FDD402", width=4),
            marker=dict(size=8),
            text=df_monthly["AVG_LINES_PER_ORDER"].round(2),
            textposition="top center",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["AVG_UNITS_PER_ORDER"],
            mode="lines+markers+text",
            name="Unidades por orden",
            yaxis="y2",
            line=dict(color="#A3A3A3", width=3, dash="dot"),
            marker=dict(size=7),
            text=df_monthly["AVG_UNITS_PER_ORDER"].round(0),
            textposition="bottom center",
        )
    )

    trend_text = "Complejidad estable"
    trend_color = "#A3A3A3"

    if len(df_monthly) >= 2:
        lines_diff = df_monthly["AVG_LINES_PER_ORDER"].iloc[-1] - df_monthly["AVG_LINES_PER_ORDER"].iloc[-2]
        units_diff = df_monthly["AVG_UNITS_PER_ORDER"].iloc[-1] - df_monthly["AVG_UNITS_PER_ORDER"].iloc[-2]

        if lines_diff > 0 and units_diff > 0:
            trend_text = "↑ Aumenta complejidad de recibo"
            trend_color = "#EF4444"
        elif lines_diff < 0 and units_diff < 0:
            trend_text = "↓ Mejora en complejidad de recibo"
            trend_color = "#22C55E"
        elif lines_diff > 0:
            trend_text = "↑ Aumentan líneas por orden"
            trend_color = "#F59E0B"

    fig.update_layout(
        title=dict(
            text="Receiving Complexity by Month",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=80, b=40),
        legend=dict(orientation="h", y=1.1),
        xaxis=dict(title="Month", showgrid=False),
        yaxis=dict(
            title="Promedio líneas por orden",
            gridcolor="rgba(253,212,2,0.08)",
            title_font=dict(color="#FDD402")
        ),
        yaxis2=dict(
            title="Promedio unidades por orden",
            overlaying="y",
            side="right",
            showgrid=False,
            title_font=dict(color="#A3A3A3")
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
        ]
    )

    return fig

def build_monthly_ontime_trend_chart(df_monthly: pd.DataFrame):
    if df_monthly is None or df_monthly.empty:
        return None

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["ONTIME_PCT"],
            mode="lines+markers+text",
            name="On Time %",
            line=dict(color="#22C55E", width=4),
            marker=dict(size=8),
            text=df_monthly["ONTIME_PCT"].round(1).astype(str) + "%",
            textposition="top center",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["INCUMPLE_PCT"],
            mode="lines+markers+text",
            name="Incumple %",
            line=dict(color="#EF4444", width=3, dash="dot"),
            marker=dict(size=7),
            text=df_monthly["INCUMPLE_PCT"].round(1).astype(str) + "%",
            textposition="bottom center",
        )
    )

    trend_text = "On Time estable"
    trend_color = "#A3A3A3"

    if len(df_monthly) >= 2:
        diff = df_monthly["ONTIME_PCT"].iloc[-1] - df_monthly["ONTIME_PCT"].iloc[-2]

        if diff > 0:
            trend_text = "↑ Mejora On Time"
            trend_color = "#22C55E"
        elif diff < 0:
            trend_text = "↓ Deterioro On Time"
            trend_color = "#EF4444"

    fig.update_layout(
        title=dict(
            text="On Time Trend by Month",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=80, b=40),
        legend=dict(orientation="h", y=1.1),
        xaxis=dict(title="Month", showgrid=False),
        yaxis=dict(
            title="Percentage",
            gridcolor="rgba(253,212,2,0.08)"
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
        ]
    )

    return fig

def build_dispatch_heatmap(df_heatmap: pd.DataFrame, x_column: str, y_column: str, metric: str = "UNITS"):
    if df_heatmap is None or df_heatmap.empty:
        return None

    required_columns = [x_column, y_column, metric, "DATE_HOVER"]
    missing_columns = [col for col in required_columns if col not in df_heatmap.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    heatmap_df = df_heatmap.copy()
    heatmap_df["WEEKDAY"] = pd.Categorical(
        heatmap_df["WEEKDAY"],
        categories=weekday_order,
        ordered=True
    )

    value_pivot = (
        heatmap_df
        .pivot_table(
            index=y_column,
            columns=x_column,
            values=metric,
            aggfunc="sum",
            fill_value=0
        )
    )

    hover_pivot = (
        heatmap_df
        .pivot_table(
            index=y_column,
            columns=x_column,
            values="DATE_HOVER",
            aggfunc="first"
        )
    )

    if x_column == "WEEKDAY":
        value_pivot = value_pivot.reindex(columns=weekday_order)
        hover_pivot = hover_pivot.reindex(columns=weekday_order)

    fig = px.imshow(
        value_pivot,
        text_auto=True,
        aspect="auto",
        color_continuous_scale=[
            [0.0, "#111111"],
            [0.2, "#2A2A2A"],
            [0.5, "#6B5E00"],
            [0.8, "#B89B00"],
            [1.0, "#FDD402"],
        ]
    )

    fig.data[0].customdata = hover_pivot.values
    fig.data[0].hovertemplate = (
        "<b>%{x}</b><br>"
        + f"{y_column}: %{{y}}<br>"
        + "Date: %{customdata}<br>"
        + f"{metric}: %{{z}}"
        + "<extra></extra>"
    )

    fig.update_layout(
        title=dict(
            text=f"Dispatch Heatmap — {metric}",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        margin=dict(l=30, r=30, t=70, b=40),
        coloraxis_colorbar=dict(
            title=metric,
            tickfont=dict(color="#F5F5F5"),
            title_font=dict(color="#F5F5F5")
        )
    )

    fig.update_xaxes(title=x_column.replace("_", " ").title(), side="top", showgrid=False)
    fig.update_yaxes(title=y_column.replace("_", " ").title(), showgrid=False)

    return fig

def build_monthly_pallet_complexity_chart(df_monthly: pd.DataFrame):
    if df_monthly is None or df_monthly.empty:
        return None

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df_monthly["MONTH"],
            y=df_monthly["AVG_PALLETS_PER_ORDER"],
            mode="lines+markers+text",
            name="Pallets per Order",
            line=dict(color="#22C55E", width=4),
            marker=dict(size=8),
            text=df_monthly["AVG_PALLETS_PER_ORDER"].round(2),
            textposition="top center",
        )
    )

    trend_text = "Pallet complexity stable"
    trend_color = "#A3A3A3"

    if len(df_monthly) >= 2:
        diff = (
            df_monthly["AVG_PALLETS_PER_ORDER"].iloc[-1]
            - df_monthly["AVG_PALLETS_PER_ORDER"].iloc[-2]
        )

        if diff > 0:
            trend_text = "↑ Increase in pallets per order"
            trend_color = "#F59E0B"
        elif diff < 0:
            trend_text = "↓ Lower pallet complexity"
            trend_color = "#22C55E"

    fig.update_layout(
        title=dict(
            text="Pallet Complexity by Month",
            x=0.02,
            font=dict(color="#F5F5F5", size=20)
        ),
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#0A0A0A",
        font=dict(color="#F5F5F5"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=80, b=40),
        legend=dict(orientation="h", y=1.1),
        xaxis=dict(title="Month", showgrid=False),
        yaxis=dict(
            title="Average Pallets per Order",
            gridcolor="rgba(253,212,2,0.08)",
            title_font=dict(color="#22C55E")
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
        ]
    )

    return fig

