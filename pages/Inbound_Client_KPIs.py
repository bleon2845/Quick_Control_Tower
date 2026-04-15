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
page_title="Inbound KPIs | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

ui.apply_global_styles()
ui.render_sidebar_brand()

ui.page_header(
    title="Inbound KPI Dashboard",
    subtitle="Client-level visibility of inbound KPIs, on-time performance, and volume trends",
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


st.subheader("ASN Detail")
st.dataframe(df_asn_detail, use_container_width=True)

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

        monthly_receiving_complexity_df = asn_analysis.calculate_monthly_receiving_complexity(df_asn_summary)
        monthly_ontime_trend_df = asn_analysis.calculate_monthly_ontime_trend(df_asn_summary)

        asn_heatmap_patterns = asn_analysis.calculate_asn_heatmap_patterns(df_asn_summary,date_column="ESTIMATEDDELIVERY")
        asn_heatmap_totals = asn_analysis.calculate_asn_heatmap_totals(df_asn_summary)

        df_asn_summary = col.format_datetime_columns(df_asn_summary, ["ESTIMATEDDELIVERY", "BOOKEDINCOMMENT"])
        st.success("File loaded successfully")

    except Exception as error:
        st.error(f"Error loading file: {error}")