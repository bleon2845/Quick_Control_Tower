import streamlit as st
import pandas as pd
import numpy as np

from services import analysis_file
from services import columns as col
from services import filters
from services import loader_csv
from utils.ui import (
    apply_global_styles,
    process_days_card,
    render_sidebar_brand,
    page_header,
    stat_card,
    section_title,
    fill_rate_card,
    units_per_order,
    value_stream_map_card,
    takt_time_card,
    ratio_ct_card,
    gap_staging_card,
)

from utils.formatters import format_number

# PAGE CONFIG ====================================
st.set_page_config(
    page_title="Analysis Operation | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_global_styles()
render_sidebar_brand()

page_header(
    title="Analysis Operation",
    subtitle="Operational analytics and flow performance."
)

# SIDEBAR FILTERS ================================
st.sidebar.markdown("### Filters")

month_filter = st.sidebar.selectbox(
    "Month",
    ["All", "January", "February", "March"]
)

client_filter = st.sidebar.selectbox(
    "Client",
    ["All", "BENECASA", "LANDERS", "SALONIN"]
)

period_filter = st.sidebar.selectbox(
    "Period",
    ["All", "Q1", "Q2", "Q3", "Q4"]
)

# FILE UPLOAD
section_title("Data Source")

uploaded_file = st.file_uploader(
    "Upload Orders CSV",
    type=["csv"],
)

dataframe = None
fillrate_metrics = None
days_process_metrics = None
days_takt_metrics = None
ct_efficiency_metrics = None
days_packed_metrics = None
value_nva_metrics = None
days_stage_metrics = None
units_pending = None


required_columns = [
    "ORDER_NUMBER","COMPANY_NAME","ORDER_STATUS",
    "CREATION_DATE","PACKED_DATE","REQUIRED_DELIVERY_DATE",
    "DESPATCH_DATE","BOX_QUANTITY","PALLETS_QUANTITY",
    "PRODUCT_SKU","PRODUCT_QTY"
]

if uploaded_file is not None:

    try:
        file_bytes = uploaded_file.read()
        dataframe = loader_csv(file_bytes, required_columns)

        df_complete = filters.apply_analysis_filters(
            dataframe,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter
        ) # Apply filters to complete dataframe for fillrate calculation
        units_pending = analysis_file.calculate_pending_units(df_complete) # Create units pending metric
    
        df_analysis = col.delete_duplicate_rows(dataframe, "ORDER_NUMBER", keep="first") # Create dataframe for analysis with unique orders
        df_analysis = filters.apply_analysis_filters(
            df_analysis,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter
        )# Apply filters to analysis dataframe
        fillrate_metrics = analysis_file.calculate_fillrate(df_analysis) # Create fillrate metrics
        
        # Handle dataframe modifications for analysis
        df_analysis = col.add_days_process_column(df_analysis) # Add DAYS_PROCESS column to analysis dataframe
        df_analysis = col.add_days_packed_column(df_analysis) # Add DAYS_PACKED column to analysis dataframe
        df_analysis = col.add_days_stage_column(df_analysis) # Add DAYS_STAGE column to analysis dataframe 

        # Analysis metrics calculations
        days_process_metrics = analysis_file.calculate_days_process(df_analysis) # Create days process metrics
        df_analysis = col.format_datetime_columns(df_analysis, ["CREATION_DATE", "DESPATCH_DATE"]) # Format datetime columns
        days_takt_metrics = analysis_file.calculate_days_takt(df_analysis) # Create days takt metrics
        ct_efficiency_metrics = analysis_file.calculate_ct_efficiency(df_analysis) # Create ct efficiency metrics
        days_packed_metrics = analysis_file.calculate_days_packed(df_analysis) # Create days packed metrics
        value_nva_metrics = analysis_file.calculate_value_nva(df_analysis) # Create value vs nva metrics
        days_stage_metrics = analysis_file.calculate_days_stage(df_analysis) # Create days stage metrics
        st.success("File loaded successfully")

    except Exception as error:
        st.error(f"Error loading file: {error}")

# MOCK DATA (SI NO HAY ARCHIVO) ==================
def generate_mock_data():

    return {
        "takt_time": 0.3,
        "cycle_time": 8.3,
        "ratio": 27.5,
        "fill_rate": 100,
        "picked_days": 4.5,
        "dispatch_days": 8.3,
        "value": 55,
        "nva": 45
    }

metrics = generate_mock_data()


# KPIs SUPERIORES ================================
section_title("Takt Time & Flow Metrics")

c1, c2, c3, c4 = st.columns(4)

with c1:

    if days_takt_metrics is not None:
        takt_time_card(
            days_takt_metrics["takt_time"],
            days_takt_metrics["available_days"],
            days_takt_metrics["total_orders"]
        )
    else:
        takt_time_card(
            0,
            0,
            0
        )

with c2:

    if days_process_metrics is not None:
        process_days_card(
            days_process_metrics["average_days"],
            days_process_metrics["median_days"],
        )
    else:
        process_days_card(
            0,
            0
        )

with c3:

    if ct_efficiency_metrics is not None:
        ratio_ct_card(
            ct_efficiency_metrics["ct_tt_ratio"],
        )
    else:
        ratio_ct_card(
            0,
        )

with c4:

    if fillrate_metrics is not None:
        fill_rate_card(
            fillrate_metrics["fill_rate"],
            fillrate_metrics["dispatched_orders"],
            fillrate_metrics["total_orders"]
        )
    else:
        fill_rate_card(
            0,
            0,
            0
        )


# VALUE STREAM MAP ================================
section_title("Value Stream Map — Valor vs. Desperdicio (NVA)")
value_stream_map_card(
    packed_avg=days_packed_metrics["average_days_packed"] if days_packed_metrics else 0,
    packed_median=days_packed_metrics["median_days_packed"] if days_packed_metrics else 0,
    dispatch_avg=days_process_metrics["average_days"] if days_process_metrics else 0,
    dispatch_median=days_process_metrics["median_days"] if days_process_metrics else 0,
    value_pct=value_nva_metrics["value_pct"] if value_nva_metrics else 0,
    nva_pct=value_nva_metrics["nva_pct"] if value_nva_metrics else 0,
)

# MUDA RADAR =======================================
section_title("Muda Radar — Lean Waste")

m1, m2, m3, m4, m5 = st.columns(5)

# Var to assign card
stage_avg = days_stage_metrics["average_days_stage"] if days_stage_metrics else 0
stage_median = days_stage_metrics["median_days_stage"] if days_stage_metrics else 0

# Cards with conditional values
with m1:
    gap_staging_card(stage_avg, "Entre Picked y Despatch")

with m2:
    units_per_order(format_number(units_pending), "Total Unidades Sin Despachar")

with m3:
    st.metric("Outbound Variability", "-")

with m4:
    st.metric("Inbound Surge", "-")

with m5:
    st.metric("Cancellations", "-")

# PRODUCTIVITY METRICS =============================
section_title("Flow & Productivity Metrics")

p1, p2, p3, p4 = st.columns(4)

p1.metric("Daily Throughput", "-")
p2.metric("WIP Days", "-")
p3.metric("Variability Index", "-")
p4.metric("Order Density", "-")

# CHARTS ==========================================
section_title("Operational Analysis")

chart1, chart2 = st.columns(2)

with chart1:

    df_chart = pd.DataFrame({
        "day": range(1, 15),
        "orders": np.random.randint(50, 200, 14)
    })

    st.line_chart(df_chart.set_index("day"))

with chart2:

    df_chart2 = pd.DataFrame({
        "month": ["Jan", "Feb", "Mar"],
        "lead_time": [9, 8, 7]
    })

    st.bar_chart(df_chart2.set_index("month"))


# KAIZEN PLAN =====================================
section_title("Kaizen — Improvement Actions")

kaizen_df = pd.DataFrame({

    "ID": ["KAI-01", "KAI-02", "KAI-03", "KAI-04"],

    "PRIORITY": [
        "P1 Immediate",
        "P1 Immediate",
        "P2 30 days",
        "P2 45 days"
    ],

    "ACTION": [
        "Eliminate Staging Gap",
        "Define SLA per channel",
        "72h Pre-Alert Protocol",
        "Outbound Heijunka"
    ],

    "OPERATIONAL IMPACT": [
        "Reduce 40-50% NVA",
        "Improve service time",
        "Prevent congestion",
        "Stabilize workload"
    ],

    "TARGET": [
        "< 2 days pick→dispatch",
        "CT/TT ≤ 1",
        "100% pre-alert",
        "Variability ≤ 200%"
    ]

})

st.dataframe(kaizen_df, use_container_width=True)

# DATAFRAME PREVIEW ===============================
if uploaded_file is not None and 'df_analysis' in locals():

    section_title("Loaded Dataset Preview")
    st.dataframe(df_analysis, use_container_width=True)

else:
    st.info("Upload a CSV file to activate the operational analysis.")
