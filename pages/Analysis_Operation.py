import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from services import out_analysis
from services import asn_analysis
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


dataframe = None
total_orders_metrics = None
process_metrics = None
otif_summary = None
cancelled_orders_metrics = None
monthly_otif_efficiency_chart = None
monthly_time_df = None
volume_metrics_df = None
workload_patterns = None
high_complexity_clients_df = None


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

        #df_complete_status = filters.apply_analysis_filters(
        #    dataframe,
        #    month_filter=month_filter,
        #    client_filter=client_filter,
        #    period_filter=period_filter
        #)# Apply filters to complete dataframe
        #df_complete_status = col.add_days_process_column(df_complete_status)
        #df_complete_status = col.add_days_packed_column(df_complete_status)
        #df_complete_status = col.add_days_stage_column(df_complete_status)
        #df_complete_status = col.add_otif_status_column(df_complete_status)
        #otif_summary = out_analysis.calculate_otif_summary(df_complete_status)
        
        df_analysis = filters.apply_analysis_filters(
            dataframe,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="CREATION_DATE",
            client_column="COMPANY_NAME"
        )

        #df_analysis = col.delete_duplicate_rows(df_analysis, "ORDER_NUMBER", keep="first")
        df_analysis = out_analysis.create_summary(df_analysis)
        df_analysis = col.add_days_process_column(df_analysis)
        df_analysis = col.add_days_packed_column(df_analysis)
        df_analysis = col.add_days_stage_column(df_analysis)
        df_analysis = col.add_otif_status_column(df_analysis)
        total_orders_metrics = out_analysis.calculate_orders(df_analysis)
        process_metrics = out_analysis.calculate_lead_time(df_analysis)
        cancelled_orders_metrics = out_analysis.calculate_orders_cancelled(df_analysis)
        otif_summary = out_analysis.calculate_otif_summary(df_analysis)
        

        # Change date format for better visualization in dataframe preview
        df_complete_status = col.format_datetime_columns(df_complete_status, ["CREATION_DATE", "PACKED_DATE", "REQUIRED_DELIVERY_DATE", "DESPATCH_DATE"])
        df_analysis = col.format_datetime_columns(df_analysis, ["CREATION_DATE", "PACKED_DATE", "REQUIRED_DELIVERY_DATE", "DESPATCH_DATE"])
        df_analysis = col.add_canonical_customer_column(df_analysis,source_column="COMPANY_NAME",target_column="CUSTOMER_GROUP")
        high_complexity_clients_df = out_analysis.calculate_high_complexity_customer_recurrence(df_analysis,client_column="CUSTOMER_GROUP")

        # Charts
        monthly_otif_efficiency_chart = out_analysis.calculate_monthly_otif_efficiency(df_analysis)
        monthly_time_df = out_analysis.calculate_monthly_lead_time_efficiency(df_analysis)
        workload_patterns = out_analysis.calculate_workload_patterns(df_analysis, date_column="CREATION_DATE")
            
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

# CHARTS ==========================================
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


f3, f4 = st.columns(2)

with f3:
    ui.section_title("Volume Analysis")
    volume_view = st.selectbox("Volume View", ["Day", "Week", "Month"], index=0) # Filter to select the period for volume analysis
                           
    if uploaded_file_status is not None and 'df_analysis' in locals(): # Charge volume metrics when file is uploaded and df_analysis is created
        volume_metrics_df = out_analysis.calculate_volume_by_period(df_analysis,date_column="CREATION_DATE",period=volume_view)

    if volume_metrics_df is not None and not volume_metrics_df.empty:
        volume_fig = charts_service.build_volume_trend_chart(volume_metrics_df, volume_view)
        st.plotly_chart(volume_fig, use_container_width=True)
    else:
        st.info("No data available to display volume trend.")

with f4:
    ui.section_title("Heatmap — Workload Patterns")
    heatmap_metric = st.selectbox("Heatmap Metric", ["UNITS", "LINES", "ORDERS"], index=0)

    if workload_patterns is not None and not workload_patterns["week_weekday_summary"].empty:
        heatmap_fig = charts_service.build_workload_heatmap(
            workload_patterns["week_weekday_summary"],
            metric=heatmap_metric
        )
        st.plotly_chart(heatmap_fig, use_container_width=True)
    else:
        st.info("No data available to display the workload heatmap.")

# DATAFRAME PREVIEW COMPLEXITY PER CUSTOMER =======
if uploaded_file_status is not None and 'df_analysis' in locals():

    ui.section_title("Dataset High Complexity Customers")
    st.dataframe(high_complexity_clients_df, use_container_width=True)

else:
    st.info("Upload a CSV file to activate the operational analysis.")


# DATAFRAME PREVIEW ===============================
if uploaded_file_status is not None and 'df_analysis' in locals():

    ui.section_title("Loaded Dataset Preview")
    st.dataframe(df_analysis, use_container_width=True)

else:
    st.info("Upload a CSV file to activate the operational analysis.")


# FILE UPLOAD =====================================
ui.section_title("Data Source")

uploaded_file_asn = st.file_uploader(
    "Upload ASN CSV",
    type=["csv"],
)

df_asn_summary = None
days_receiving_metrics = None
ontime_summary = None
ontime_complexity_df = None
pending_receiving_metrics = None
monthly_receiving_status_df = None
asn_volume_df = None

# ASN FILE UPLOAD =================================
required_columns_asn = [
    "CLIENT","ASNID","ASNSTATUS","POREFERENCE","WAREHOUSE","ESTIMATEDDELIVERY","ESTIMATEDTIMETODOCK",
    "WAREHOUSEBOOKEDDATE","BOOKEDINCOMMENT","SUPPLIER","SKU","NAME","EAN","QUANTITYEXPECTED","QUANTITYBOOKED",
    "QUANTITYEXPECTEDLEFT","CATEGORIES","BATCHNOS","HOURSLOGGED"
]

if uploaded_file_asn is not None:

    try:
        file_bytes = uploaded_file_asn.read()
        dataframe = loader_csv(file_bytes, required_columns_asn)

        df_complete_asn = col.fix_day_first_mixed_datetime_columns(dataframe,["ESTIMATEDDELIVERY", "BOOKEDINCOMMENT"])

        df_complete_asn = filters.apply_analysis_filters(
            df_complete_asn,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="ESTIMATEDDELIVERY",
            client_column="CLIENT"
        )

        df_asn_summary = asn_analysis.build_asn_summary_dataframe(df_complete_asn)        
        df_asn_summary = asn_analysis.add_days_receiving_column(df_asn_summary)
        df_asn_summary = asn_analysis.add_ontime_column(df_asn_summary, target_days=1)
        df_asn_summary = asn_analysis.add_receiving_quantity_columns(df_asn_summary)

        days_receiving_metrics = asn_analysis.calculate_days_receiving_metrics(df_asn_summary)
        ontime_summary = asn_analysis.calculate_ontime_summary(df_asn_summary)
        ontime_complexity_df = asn_analysis.calculate_ontime_complexity_summary(df_asn_summary)
        pending_receiving_metrics = asn_analysis.calculate_pending_receiving_metrics(df_asn_summary)
        monthly_receiving_status_df = asn_analysis.calculate_monthly_receiving_status(df_asn_summary)

        df_asn_summary = col.format_datetime_columns(df_asn_summary, ["ESTIMATEDDELIVERY", "BOOKEDINCOMMENT"])
        st.success("File loaded successfully")

    except Exception as error:
        st.error(f"Error loading file: {error}")


ui.section_title("ASN Receiving KPIs")

a1, a2, a3, a4 = st.columns(4)

with a1:
    if days_receiving_metrics is not None:
        ui.days_receiving_card(
            days_receiving_metrics["average_days_receiving"],
            days_receiving_metrics["median_days_receiving"]
        )
    else:
        ui.days_receiving_card(0, 0)

with a2:
    if ontime_summary is not None:
        ui.ontime_cumple_card(
            ontime_summary["cumple"]["percentage"],
            ontime_summary["cumple"]["orders_count"],
            ontime_summary["total_orders"]
        )
    else:
        ui.ontime_cumple_card(0, 0, 0)

with a3:
    if ontime_summary is not None:
        ui.ontime_incumple_card(
            ontime_summary["incumple"]["percentage"],
            ontime_summary["incumple"]["orders_count"],
            ontime_summary["total_orders"]
        )
    else:
        ui.ontime_incumple_card(0, 0, 0)

with a4:
    if pending_receiving_metrics is not None:
        ui.pending_receiving_card(
            pending_receiving_metrics["pending_units"],
            pending_receiving_metrics["pending_pct"]
        )
    else:
        ui.pending_receiving_card(0, 0)

ui.section_title("Receiving Complexity — Cumple vs Incumple")

if ontime_complexity_df is not None and not ontime_complexity_df.empty:
    fig_ontime_complexity = charts_service.build_ontime_complexity_chart(ontime_complexity_df)
    st.plotly_chart(fig_ontime_complexity, use_container_width=True)
else:
    st.info("No data available to display the receiving complexity chart.")

ui.section_title("Monthly Receiving Status")

if monthly_receiving_status_df is not None and not monthly_receiving_status_df.empty:
    fig_monthly_receiving = charts_service.build_monthly_receiving_status_chart(monthly_receiving_status_df)
    st.plotly_chart(fig_monthly_receiving, use_container_width=True)
else:
    st.info("No data available to display the monthly receiving status chart.")

asn_volume_view_label = st.selectbox(
    "ASN Volume View",
    ["Day", "Week", "Month"],
    index=0
)

asn_volume_view_map = {
    "Day": "day",
    "Week": "week",
    "Month": "month"
}

asn_volume_view = asn_volume_view_map[asn_volume_view_label]


if df_asn_summary is not None and not df_asn_summary.empty:
    asn_volume_df = asn_analysis.calculate_asn_volume_by_period(
        df_asn_summary,
        date_column="ESTIMATEDDELIVERY",
        period=asn_volume_view
    )


ui.section_title("ASN Volume Trend")

if asn_volume_df is not None and not asn_volume_df.empty:
    fig_asn_volume = charts_service.build_asn_volume_trend_chart(asn_volume_df, asn_volume_view)
    st.plotly_chart(fig_asn_volume, use_container_width=True)
else:
    st.info("Upload ASN file to view the ASN volume trend chart.")

# DATAFRAME PREVIEW ===============================
if uploaded_file_asn is not None and 'df_asn_summary' in locals():

    ui.section_title("Loaded Dataset Preview")
    st.dataframe(df_asn_summary, use_container_width=True)

else:
    st.info("Upload a CSV file to activate the operational analysis.")
