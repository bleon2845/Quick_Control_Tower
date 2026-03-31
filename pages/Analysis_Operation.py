import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from services import analysis_file
from services import charts_service
from services import columns as col
from services import filters
from services import loader_csv
import utils.ui as ui

from utils.formatters import format_number

# PAGE CONFIG ====================================
st.set_page_config(
    page_title="Analysis Operation | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

ui.apply_global_styles()
ui.render_sidebar_brand()

ui.page_header(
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
ui.section_title("Data Source")

uploaded_file_status = st.file_uploader(
    "Upload Orders CSV",
    type=["csv"],
)

uploaded_file_asn = st.file_uploader(
    "Upload ASN CSV",
    type=["csv"],
)

dataframe = None
total_orders_metrics = None
process_metrics = None
otif_summary = None
cancelled_orders_metrics = None
monthly_otif_efficiency_chart = None
monthly_time_df = None



required_columns_status = [
    "ORDER_NUMBER","COMPANY_NAME","ORDER_STATUS",
    "CREATION_DATE","PACKED_DATE","REQUIRED_DELIVERY_DATE",
    "DESPATCH_DATE","BOX_QUANTITY","PALLETS_QUANTITY",
    "PRODUCT_SKU","PRODUCT_QTY"
]

if uploaded_file_status is not None:

    try:
        file_bytes = uploaded_file_status.read()
        dataframe = loader_csv(file_bytes, required_columns_status)

        df_complete_status = filters.apply_analysis_filters(
            dataframe,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter
        )# Apply filters to complete dataframe
        df_complete_status = col.add_days_process_column(df_complete_status)
        df_complete_status = col.add_days_packed_column(df_complete_status)
        df_complete_status = col.add_days_stage_column(df_complete_status)
        df_complete_status = col.add_otif_status_column(df_complete_status)
        #otif_summary = analysis_file.calculate_otif_summary(df_complete_status)
        

        df_analysis = filters.apply_analysis_filters(
            dataframe,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter
        )# Apply filters to analysis dataframe

        #df_analysis = col.delete_duplicate_rows(df_analysis, "ORDER_NUMBER", keep="first")
        df_analysis = analysis_file.create_summary(df_analysis)
        df_analysis = col.add_days_process_column(df_analysis)
        df_analysis = col.add_days_packed_column(df_analysis)
        df_analysis = col.add_days_stage_column(df_analysis)
        df_analysis = col.add_otif_status_column(df_analysis)
        total_orders_metrics = analysis_file.calculate_orders(df_analysis)
        process_metrics = analysis_file.calculate_lead_time(df_analysis)
        cancelled_orders_metrics = analysis_file.calculate_orders_cancelled(df_analysis)
        otif_summary = analysis_file.calculate_otif_summary(df_analysis)

        # Change date format for better visualization in dataframe preview
        df_complete_status = col.format_datetime_columns(df_complete_status, ["CREATION_DATE", "PACKED_DATE", "REQUIRED_DELIVERY_DATE", "DESPATCH_DATE"])
        df_analysis = col.format_datetime_columns(df_analysis, ["CREATION_DATE", "PACKED_DATE", "REQUIRED_DELIVERY_DATE", "DESPATCH_DATE"])

        # Charts
        monthly_otif_efficiency_chart = analysis_file.calculate_monthly_otif_efficiency(df_analysis)
        monthly_time_df = analysis_file.calculate_monthly_lead_time_efficiency(df_analysis)
            
        st.success("File loaded successfully")

    except Exception as error:
        st.error(f"Error loading file: {error}")

required_columns_asn = [
    "CLIENT","ASNID","ASNSTATUS","POREFERENCE","WAREHOUSE","ESTIMATEDDELIVERY","ESTIMATEDTIMETODOCK",
    "WAREHOUSEBOOKEDDATE","BOOKEDINCOMMENT","SUPPLIER","SKU","NAME","EAN","QUANTITYEXPECTED","QUANTITYBOOKED",
    "QUANTITYEXPECTEDLEFT","CATEGORIES","BATCHNOS","HOURSLOGGED"
]

if uploaded_file_asn is not None:

    try:
        file_bytes = uploaded_file_asn.read()
        dataframe = loader_csv(file_bytes, required_columns_asn)

        df_complete_asn = filters.apply_analysis_filters(
            dataframe,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter
        )
        st.success("File loaded successfully")

    except Exception as error:
        st.error(f"Error loading file: {error}")


# KPIs SUPERIORES ================================
ui.section_title("Outbound Performance")

c1, c2, c3, c4 = st.columns(4)

with c1:
    if total_orders_metrics is not None:
        ui.total_orders_card(
            total_orders_metrics["fill_rate"],
            total_orders_metrics["dispatched_orders"],
            total_orders_metrics["total_orders"],
        )
    else:
        ui.total_orders_card(0, 0, 0)

with c2:
    if cancelled_orders_metrics is not None:
        ui.cancelled_orders_card(
            cancelled_orders_metrics["cancellation_rate"],
            cancelled_orders_metrics["cancelled_orders"],
            cancelled_orders_metrics["total_orders"],
        )
    else:
        ui.cancelled_orders_card(0, 0, 0)

with c3:
    if otif_summary is not None:
        ui.cumple_otif_card(
            otif_summary["cumple"]["percentage"],
            otif_summary["cumple"]["avg_lines_per_order"],
            otif_summary["cumple"]["avg_units_per_order"],
            otif_summary["cumple"]["orders_count"],
            otif_summary["total_orders"]
        )
    else:
        ui.cumple_otif_card(0, 0, 0, 0, 0)

with c4:
    if otif_summary is not None:
        ui.incumple_otif_card(
            otif_summary["incumple"]["percentage"],
            otif_summary["incumple"]["avg_lines_per_order"],
            otif_summary["incumple"]["avg_units_per_order"],
            otif_summary["incumple"]["orders_count"],
            otif_summary["total_orders"]
        )
    else:
        ui.incumple_otif_card(0, 0, 0, 0, 0)


# CHARTS ==========================================
ui.section_title("Operational Analysis")
f1, f2 = st.columns(2)

with f1:
    ui.section_title("Monthly Picking Efficiency")
    if monthly_otif_efficiency_chart is not None and not monthly_otif_efficiency_chart.empty:
        efficiency_fig = charts_service.build_monthly_otif_efficiency_line_chart(monthly_otif_efficiency_chart)
        st.plotly_chart(efficiency_fig, use_container_width=True)
    else:
        st.info("No data available to display the OTIF efficiency trend chart.")

with f2:
    ui.section_title("Monthly Lead Time Efficiency")
    if monthly_time_df is not None and not monthly_time_df.empty:
        fig = charts_service.build_lead_time_efficiency_chart(monthly_time_df)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data available to display the lead time efficiency trend chart.")

# VALUE STREAM MAP ================================
ui.section_title("Value Stream Map")

ui.value_stream_map_card(
    picking_avg=process_metrics["picking_time"]["avg"] if process_metrics else 0,
    picking_median=process_metrics["picking_time"]["median"] if process_metrics else 0,

    packed_avg=process_metrics["stage_time"]["avg"] if process_metrics else 0,
    packed_median=process_metrics["stage_time"]["median"] if process_metrics else 0,
    
    dispatch_avg=process_metrics["lead_time"]["avg"] if process_metrics else 0,
    dispatch_median=process_metrics["lead_time"]["median"] if process_metrics else 0,
)

# MUDA RADAR =======================================
ui.section_title("Muda Radar — Lean Waste")

# PRODUCTIVITY METRICS =============================
ui.section_title("Flow Metrics & Heijunka")

# CHARTS ==========================================
ui.section_title("Operational Analysis")

# KAIZEN PLAN =====================================
ui.section_title("Kaizen — Improvement Actions")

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
if uploaded_file_status is not None and 'df_analysis' in locals():

    ui.section_title("Loaded Dataset Preview")
    st.dataframe(df_analysis, use_container_width=True)

else:
    st.info("Upload a CSV file to activate the operational analysis.")
