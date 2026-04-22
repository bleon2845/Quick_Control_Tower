
import plotly.express as px
from services import out_analysis
from services import asn_analysis
from services import charts_service

from services import filters
import utils.ui as ui
from io import BytesIO
import openpyxl as pxl
from utils.formatters import format_number
from services.loader import loader_csv
from services.api.orders_list import get_orders_dataframes




# UPLOAD FRAMEWORKS ====================================================================
import streamlit as st
import pandas as pd
import numpy as np
from services.api.asn_list import get_asn_dataframes # Import ASN API
from services.constants.asn_constants import ASN_DETAIL_RENAME_MAP # Import dictionary to rename columns in ASN Data
from services import columns as col # Import functions to modify columns in DataFrames
from services.transform import extract_asn_dataframes # Function to convert a dictionary to a DataFrame


# PAGE CONFIG ====================================================================
st.set_page_config(
page_title="Analysis Operation | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

ui.apply_global_styles()
ui.render_sidebar_brand()

ui.page_header(
    title="Inbound Operation Analysis",
    subtitle="Analysis of inbound performance",
)

# SIDEBAR FILTERS ====================================================================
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


ui.section_title("Data Source")
# CONNECT API ====================================================================
@st.cache_data(show_spinner="Loading ASN data from API...")
def load_asn():
    asn_data = get_asn_dataframes(endpoint="/api/ASN/List")

    return {
        "asn_detail": asn_data["asn_detail"].copy(),
        "asn_item_allocations": asn_data["asn_item_allocations"].copy(),
        "asn_item_namevalues": asn_data["asn_item_namevalues"].copy(),
    }

# TRANSFORM ASN DATAFRAMES ====================================================================
try:
    asn_data = load_asn()

    df_asn_detail, df_allocations, df_namevalues = extract_asn_dataframes(asn_data)

    st.success("ASN data loaded successfully from API")

except Exception as error:
    st.error(f"Error loading ASN data: {error}")



def transform_asn_data(asn_data: dict) -> tuple:
    df_asn_detail = asn_data["asn_detail"].copy()
    df_allocations = asn_data["asn_item_allocations"].copy()
    df_namevalues = asn_data["asn_item_namevalues"].copy()

    # Transformación básica
    df_asn_detail = col.rename_columns(df_asn_detail, ASN_DETAIL_RENAME_MAP)

    return df_asn_detail, df_allocations, df_namevalues

# SHOW DATAFRAMES ====================================================================
asn_data = load_asn()

df_asn_detail = asn_data["asn_detail"]
df_allocations = asn_data["asn_item_allocations"]
df_namevalues = asn_data["asn_item_namevalues"]
df_asn_detail = col.convert_api_asn_datetime_columns_to_mdy(
    df_asn_detail,
    [
        "ESTIMATEDDELIVERY",
        "ESTIMATEDTIMETODOCK",
        "WAREHOUSEBOOKEDDATE",
        "BOOKEDINDATE",
        "LASTUPDATED",
    ],
)
df_asn_detail_view = col.format_datetime_columns(
    df_asn_detail,
    [
        "ESTIMATEDDELIVERY",
        "ESTIMATEDTIMETODOCK",
        "WAREHOUSEBOOKEDDATE",
        "BOOKEDINDATE",
        "LASTUPDATED",
    ],
)

st.subheader("ASN Detail")
st.dataframe(df_asn_detail_view, use_container_width=True)

st.subheader("ASN Item Allocations")
st.dataframe(df_allocations, use_container_width=True)

st.subheader("ASN Item NameValues")
st.dataframe(df_namevalues, use_container_width=True)





# FILE UPLOAD =====================================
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
monthly_receiving_complexity_df = None
monthly_ontime_trend_df = None


asn_heatmap_patterns = None
asn_heatmap_totals = None
asn_heatmap_dimension = "Week x Day"
asn_heatmap_metric = "UNITS"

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

        df_complete_asn = col.fix_day_first_mixed_datetime_columns(
            dataframe,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINCOMMENT",
            ],
        )

        df_complete_asn = filters.apply_analysis_filters(
            df_complete_asn,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="ESTIMATEDDELIVERY",
            client_column="CLIENT"
        )

        df_asn_detail_view = col.format_datetime_columns(
            df_complete_asn,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINCOMMENT",
            ],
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

        monthly_receiving_complexity_df = asn_analysis.calculate_monthly_receiving_complexity(df_asn_summary)
        monthly_ontime_trend_df = asn_analysis.calculate_monthly_ontime_trend(df_asn_summary)

        asn_heatmap_patterns = asn_analysis.calculate_asn_heatmap_patterns(df_asn_summary,date_column="ESTIMATEDDELIVERY")
        asn_heatmap_totals = asn_analysis.calculate_asn_heatmap_totals(df_asn_summary)

        df_asn_summary = col.format_datetime_columns(
            df_asn_summary,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINCOMMENT",
            ],
        )
        st.success("File loaded successfully")
        st.subheader("ASN Detail")
        st.dataframe(df_asn_detail_view, use_container_width=True)

    except Exception as error:
        st.error(f"Error loading file: {error}")


ui.section_title("ASN Receiving KPIs")

c5, c6, c7, c8 = st.columns(4)

with c5:
    if days_receiving_metrics is not None:
        ui.days_receiving_card(
            days_receiving_metrics["average_days_receiving"],
            days_receiving_metrics["median_days_receiving"]
        )
    else:
        ui.days_receiving_card(0, 0)

with c6:
    if ontime_summary is not None:
        ui.ontime_cumple_card(
            ontime_summary["cumple"]["percentage"],
            ontime_summary["cumple"]["orders_count"],
            ontime_summary["total_orders"]
        )
    else:
        ui.ontime_cumple_card(0, 0, 0)

with c7:
    if ontime_summary is not None:
        ui.ontime_incumple_card(
            ontime_summary["incumple"]["percentage"],
            ontime_summary["incumple"]["orders_count"],
            ontime_summary["total_orders"]
        )
    else:
        ui.ontime_incumple_card(0, 0, 0)

with c8:
    if pending_receiving_metrics is not None:
        ui.pending_receiving_card(
            pending_receiving_metrics["pending_units"],
            pending_receiving_metrics["pending_pct"]
        )
    else:
        ui.pending_receiving_card(0, 0)


f5, f6 = st.columns(2)

with f5:
    ui.section_title("Receiving Complexity by Month")
    if monthly_receiving_complexity_df is not None and not monthly_receiving_complexity_df.empty:
        fig_receiving_complexity = charts_service.build_monthly_receiving_complexity_chart(
            monthly_receiving_complexity_df
        )
        st.plotly_chart(fig_receiving_complexity, use_container_width=True)
    else:
        st.info("No data available to display the monthly receiving complexity chart.")

with f6:
    ui.section_title("On Time Trend by Month")
    if monthly_ontime_trend_df is not None and not monthly_ontime_trend_df.empty:
        fig_monthly_ontime = charts_service.build_monthly_ontime_trend_chart(
            monthly_ontime_trend_df
        )
        st.plotly_chart(fig_monthly_ontime, use_container_width=True)
    else:
        st.info("No data available to display the monthly on time trend chart.")


f7, f8 = st.columns(2)

with f7:
    ui.section_title("Receiving Complexity")
    if ontime_complexity_df is not None and not ontime_complexity_df.empty:
        fig_ontime_complexity = charts_service.build_ontime_complexity_chart(ontime_complexity_df)
        st.plotly_chart(fig_ontime_complexity, use_container_width=True)
    else:
        st.info("No data available to display the receiving complexity chart.")

with f8:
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

# HEATMAP CONFIGURATION ============================
asn_heatmap_dimension = st.selectbox(
    "ASN Heatmap Dimension",
    ["Week x Day", "Month x Day"],
    index=0
)

asn_heatmap_metric = st.selectbox(
    "ASN Heatmap Metric",
    ["UNITS", "ORDERS", "LINES", "PALLETS"],
    index=0
)

ui.section_title("ASN Totals by Selected Filter")

aht1, aht2, aht3, aht4 = st.columns(4)

with aht1:
    ui.dispatch_total_card(
        "Units",
        format_number(asn_heatmap_totals["units"]) if asn_heatmap_totals else "0"
    )

with aht2:
    ui.dispatch_total_card(
        "Orders",
        format_number(asn_heatmap_totals["orders"]) if asn_heatmap_totals else "0"
    )

with aht3:
    ui.dispatch_total_card(
        "Lines",
        format_number(asn_heatmap_totals["lines"]) if asn_heatmap_totals else "0"
    )

with aht4:
    ui.dispatch_total_card(
        "Pallets",
        format_number(asn_heatmap_totals["pallets"]) if asn_heatmap_totals else "0"
    )

asn_heatmap_df = None
asn_x_column = "WEEKDAY"
asn_y_column = "YEAR_WEEK"

if asn_heatmap_patterns is not None:
    if asn_heatmap_dimension == "Week x Day":
        asn_heatmap_df = asn_heatmap_patterns["week_day"]
        asn_x_column = "WEEKDAY"
        asn_y_column = "YEAR_WEEK"

    elif asn_heatmap_dimension == "Month x Day":
        asn_heatmap_df = asn_heatmap_patterns["month_day"]
        asn_x_column = "WEEKDAY"
        asn_y_column = "MONTH"

ui.section_title("ASN Heatmap")
if asn_heatmap_df is not None and not asn_heatmap_df.empty:
    asn_heatmap_fig = charts_service.build_dispatch_heatmap(
        asn_heatmap_df,
        x_column=asn_x_column,
        y_column=asn_y_column,
        metric=asn_heatmap_metric
    )
    st.plotly_chart(asn_heatmap_fig, use_container_width=True)
else:
    st.info("No data available to display ASN heatmap.")


# ASN VOLUME TREND CHART ============================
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


st.dataframe(df_asn_summary, use_container_width=True)

# OUTBOUND SECTION =================================
ui.page_header(
    title="Outbound Operation Analysis",
    subtitle="Analysis of outbound performance",
)

# FILE UPLOAD ======================================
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
monthly_pallet_complexity_df = None

dispatch_heatmap_patterns = None
dispatch_totals = None
heatmap_dimension = "Week x Day"
heatmap_metric = "UNITS"
pending_orders_metrics = None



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
            period_filter=period_filter,
        )# Apply filters to complete dataframe
        df_complete_status = col.add_days_process_column(df_complete_status)
        df_complete_status = col.add_days_packed_column(df_complete_status)
        df_complete_status = col.add_days_stage_column(df_complete_status)
        df_complete_status = col.add_otif_status_column(df_complete_status)
        otif_summary = out_analysis.calculate_otif_summary(df_complete_status)
        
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
        pending_orders_metrics = out_analysis.calculate_pending_orders(df_analysis)
        
        # Calculations for heatmap patterns and totals
        dispatch_heatmap_patterns = out_analysis.calculate_dispatch_heatmap_patterns(df_analysis,date_column="DESPATCH_DATE")
        dispatch_totals = out_analysis.calculate_dispatch_totals(df_analysis)

        # Change date format for better visualization in dataframe preview
        df_complete_status = col.format_datetime_columns(df_complete_status, ["CREATION_DATE", "PACKED_DATE", "REQUIRED_DELIVERY_DATE", "DESPATCH_DATE"])
        df_analysis = col.format_datetime_columns(df_analysis, ["CREATION_DATE", "PACKED_DATE", "REQUIRED_DELIVERY_DATE", "DESPATCH_DATE"])

        # Charts
        monthly_otif_efficiency_chart = out_analysis.calculate_monthly_otif_efficiency(df_analysis)
        monthly_time_df = out_analysis.calculate_monthly_lead_time_efficiency(df_analysis)
        monthly_pallet_complexity_df = out_analysis.calculate_monthly_pallet_complexity(df_analysis)
        workload_patterns = out_analysis.calculate_workload_patterns(df_analysis, date_column="CREATION_DATE")
            
        st.success("File loaded successfully")

    except Exception as error:
        st.error(f"Error loading file: {error}")

# KPIs SUPERIORES ================================
ui.section_title("Outbound Performance")

c1, c2, c3, c4, c5 = st.columns(5)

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
    if pending_orders_metrics is not None:
        ui.pending_orders_card(
            pending_orders_metrics["pending_orders"],
            pending_orders_metrics["total_orders"],
            pending_orders_metrics["percentage"]
        )
    else:
        ui.pending_orders_card(0, 0, 0)

with c4:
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

with c5:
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

# HEATMAP CONFIGURATION ============================
ui.section_title("Dispatch Totals by Selected Filter")

heatmap_dimension = st.selectbox(
    "Heatmap Dimension",
    ["Week x Day", "Month x Day"],
    index=0
)

heatmap_metric = st.selectbox(
    "Heatmap Metric",
    ["UNITS", "ORDERS", "LINES", "PALLETS"],
    index=0
)

col_left, col_right = st.columns([1,3])

with col_left:
    ui.dispatch_total_card(
        "Units",
        format_number(dispatch_totals["units"]) if dispatch_totals else "0"
    )

with col_left:
    ui.dispatch_total_card(
        "Orders",
        format_number(dispatch_totals["orders"]) if dispatch_totals else "0"
    )

with col_left:
    ui.dispatch_total_card(
        "Lines",
        format_number(dispatch_totals["lines"]) if dispatch_totals else "0"
    )

with col_left:
    ui.dispatch_total_card(
        "Pallets",
        format_number(dispatch_totals["pallets"]) if dispatch_totals else "0"
    )

heatmap_df = None
x_column = "WEEKDAY"
y_column = "YEAR_WEEK"

with col_right:
    if dispatch_heatmap_patterns is not None:
        if heatmap_dimension == "Week x Day":
            heatmap_df = dispatch_heatmap_patterns["week_day"]
            x_column = "WEEKDAY"
            y_column = "YEAR_WEEK"

        elif heatmap_dimension == "Month x Day":
            heatmap_df = dispatch_heatmap_patterns["month_day"]
            x_column = "WEEKDAY"
            y_column = "MONTH"

    if heatmap_df is not None and not heatmap_df.empty:
        dispatch_heatmap_fig = charts_service.build_dispatch_heatmap(
            heatmap_df,
            x_column=x_column,
            y_column=y_column,
            metric=heatmap_metric
        )
        st.plotly_chart(dispatch_heatmap_fig, use_container_width=True)
    else:
        st.info("No data available to display dispatch heatmap.")


ui.section_title("Volume Analysis")
volume_view = st.selectbox("Volume View", ["Day", "Week", "Month"], index=0) # Filter to select the period for volume analysis
                        
if uploaded_file_status is not None and 'df_analysis' in locals(): # Charge volume metrics when file is uploaded and df_analysis is created
    volume_metrics_df = out_analysis.calculate_volume_by_period(df_analysis,date_column="CREATION_DATE",period=volume_view)

if volume_metrics_df is not None and not volume_metrics_df.empty:
    volume_fig = charts_service.build_volume_trend_chart(volume_metrics_df, volume_view)
    st.plotly_chart(volume_fig, use_container_width=True)
else:
    st.info("No data available to display volume trend.")


ui.section_title("Monthly Pallet Complexity")

if monthly_pallet_complexity_df is not None and not monthly_pallet_complexity_df.empty:
    pallet_complexity_fig = charts_service.build_monthly_pallet_complexity_chart(
        monthly_pallet_complexity_df
    )
    st.plotly_chart(pallet_complexity_fig, use_container_width=True)
else:
    st.info("No data available to display pallet complexity trend.")


