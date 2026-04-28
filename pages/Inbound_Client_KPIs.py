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
from services.loader import normalize_columns, validate_columns
from services.api.orders_list import get_orders_dataframes




# UPLOAD FRAMEWORKS ====================================================================
import streamlit as st
import pandas as pd
import numpy as np
from services.api.asn_list import get_asn_dataframes # Import ASN API
from services.constants.asn_constants import ASN_DETAIL_RENAME_MAP # Import dictionary to rename columns in ASN Data
from services import columns as col # Import functions to modify columns in DataFrames
from services.transform import extract_asn_dataframes # Function to convert a dictionary to a DataFrame


# COMMON FILE LOADER ============================================================
def load_tabular_file(uploaded_file, required_columns: list) -> pd.DataFrame:
    file_bytes = uploaded_file.read()
    file_name = uploaded_file.name.lower()

    if file_name.endswith((".xlsx", ".xls")):
        dataframe = pd.read_excel(BytesIO(file_bytes))
        dataframe = normalize_columns(dataframe)
        validation = validate_columns(dataframe, required_columns)

        if not validation["is_valid"]:
            raise ValueError(f"Missing columns: {validation['missing_columns']}")

        return dataframe

    return loader_csv(file_bytes, required_columns)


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

_current_year = pd.Timestamp.now().year
_year_options = ["All"] + [str(y) for y in range(2020, _current_year + 2)]
year_filter = st.sidebar.selectbox(
    "Year",
    _year_options,
)

month_filter = st.sidebar.selectbox(
    "Month",
    ["All", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
)

period_filter = st.sidebar.selectbox(
    "Period",
    ["All", "Q1", "Q2", "Q3", "Q4"]
)

client_filter = st.sidebar.selectbox(
    "Client",
    ["All", "BENECASA", "LANDERS", "SALONIN"]
)



on_time_thresholds_by_type = {
    "NORMAL": 2,
    "RETURN": 7,
}

orders_compliance_summary = {
    "total_orders": 0,
    "on_time_orders": 0,
    "late_orders": 0,
    "on_time_pct": 0,
    "late_pct": 0,
    "quantity_expected": 0,
    "quantity_received": 0,
    "quantity_pending": 0,
    "total_lines": 0,
}

columns_rename_from_api = {
    "ITEM_QUANTITYEXPECTED": "QUANTITYEXPECTED",
    "ITEM_QUANTITYRECEIEVED": "QUANTITYRECEIEVED",
    "ITEM_SKU": "SKU",
    "ITEM_QUANTITYBOOKED": "QUANTITYBOOKED",
    "ITEM_ONORDER": "QUANTITYEXPECTEDLEFT",
}


ui.section_title("Data Source")
if "asn_data_source" not in st.session_state:
    st.session_state["asn_data_source"] = "API"

selected_asn_source = st.radio(
    "Choose ASN source",
    ["API", "Excel/CSV"],
    horizontal=True,
    key="asn_source_selector",
)

if st.button("Apply ASN source"):
    st.session_state["asn_data_source"] = selected_asn_source

st.caption(f"Current ASN source: {st.session_state['asn_data_source']}")

# CONNECT API ====================================================================
@st.cache_data(show_spinner="Loading ASN data from API...")
def load_asn():
    asn_data = get_asn_dataframes(endpoint="/api/ASN/List")

    return {
        "asn_detail": asn_data["asn_detail"].copy(),
        "asn_item_allocations": asn_data["asn_item_allocations"].copy(),
        "asn_item_namevalues": asn_data["asn_item_namevalues"].copy(),
    }

# TRANSFORM ASN API DATAFRAMES ====================================================================
if st.session_state["asn_data_source"] == "API":
    try:
        asn_data = load_asn()

        df_asn_detail, df_allocations, df_namevalues = extract_asn_dataframes(asn_data)

        df_complete_asn = df_asn_detail.copy()

        # Delete columns that are not needed for the charts
        df_complete_asn = col.delete_columns(df_complete_asn, ["PRODUCTSUPPLIERID", "ASNSTATUS_COLOUR", "ASNSTATUS_TEXTCOLOUR", "ASNSTATUS_ID",
         "ASNSTATUS_LASTUPDATEDBYUSER","ASNSTATUSID","WAREHOUSEID","CLIENTID","_REQUESTED_CLIENT_ID","ITEM_ASNID","ITEM_PRODUCTID","ITEM_SSCCNUMBER",
         "ITEM_EAN","ITEM_UPC","ITEM_HASSERIALNUMBER","ITEM_HASEXPIRYDATE","ITEM_HASBATCHNUMBER","ITEM_ID", "ITEM_LASTUPDATEDBYUSER", "ITEM_LASTUPDATED",
          "ASNSTATUS_LASTUPDATED"])

        # Rename columns same with upload file
        df_complete_asn = col.rename_columns(df_complete_asn, columns_rename_from_api)

        # Convert datetime columns to M/D/Y format to use in the charts
        df_complete_asn = col.convert_api_asn_datetime_columns_to_mdy(
            df_complete_asn,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINDATE",
                "LASTUPDATED",
            ],
        )

        # Apply filters to the dataframe
        df_complete_asn = filters.apply_analysis_filters(
            df_complete_asn,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="ESTIMATEDDELIVERY",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )


        # Format datetime columns to M/D/Y format to display in the UI
        df_asn_detail_view = col.format_datetime_columns(
            df_complete_asn,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINDATE",
                "LASTUPDATED",
                "BOOKEDINCOMMENT",
            ],
        )

        # Add business days difference column
        df_complete_asn = col.add_business_days_diff_column(
            df_complete_asn,
            new_column_name="DAYS_PROCESS",
            end_date_column="BOOKEDINDATE",
            start_date_column="ESTIMATEDTIMETODOCK",
            fallback_start_date_column="ESTIMATEDDELIVERY",
        )

        # classify POREFERENCE as RETURN/NORMAL
        df_complete_asn = col.add_type_from_poreference_column(
            df_complete_asn,
            source_column="POREFERENCE",
            target_column="TYPE",
        )

        # Add on time status column using TYPE thresholds
        df_complete_asn = col.add_on_time_status_column(
            df_complete_asn,
            source_days_column="DAYS_PROCESS",
            target_column="ON_TIME",
            threshold_days=2,
            type_column="TYPE",
            thresholds_by_type=on_time_thresholds_by_type,
        )

        # Format datetime columns to M/D/Y format to display in the UI
        df_asn_detail_view = col.format_datetime_columns(
            df_complete_asn,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINDATE",
                "LASTUPDATED",
                "BOOKEDINCOMMENT",
            ],
        )

        # Calculate count and sum to cards
        orders_compliance_summary = asn_analysis.calculate_poreference_on_time_summary(
            df_complete_asn,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )

        st.success("ASN data loaded successfully from API")

        st.subheader("ASN Detail")
        st.dataframe(df_asn_detail_view, use_container_width=True)

        st.subheader("ASN Item Allocations")
        st.dataframe(df_allocations, use_container_width=True)

        st.subheader("ASN Item NameValues")
        st.dataframe(df_namevalues, use_container_width=True)

    except Exception as error:
        st.error(f"Error loading ASN data: {error}")









# TRANSFORM EXCEL/CSV ASN DATAFRAMES =====================================
uploaded_file_asn = None
if st.session_state["asn_data_source"] == "Excel/CSV":
    uploaded_file_asn = st.file_uploader(
        "Upload ASN file (Excel or CSV)",
        type=["csv", "xlsx", "xls"],
    )


# ASN FILE UPLOAD =================================
required_columns_asn = [
    "CLIENT","ASNID","ASNSTATUS","POREFERENCE","WAREHOUSE","ESTIMATEDDELIVERY","ESTIMATEDTIMETODOCK",
    "WAREHOUSEBOOKEDDATE","BOOKEDINCOMMENT","SUPPLIER","SKU","NAME","EAN","QUANTITYEXPECTED","QUANTITYBOOKED",
    "QUANTITYEXPECTEDLEFT","CATEGORIES","BATCHNOS","HOURSLOGGED"
]

if uploaded_file_asn is not None:

    try:
        dataframe = load_tabular_file(uploaded_file_asn, required_columns_asn)

        # Convert datetime columns to M/D/Y format to use in the charts 
        df_complete_asn = col.convert_api_asn_datetime_columns_to_mdy(
            dataframe,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINCOMMENT",
            ],
        )

        # Format datetime columns to M/D/Y format to display in the UI
        df_asn_detail_view = col.format_datetime_columns(
            df_complete_asn,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINCOMMENT",
            ],
        )

        # Apply filters to the dataframe
        df_complete_asn = filters.apply_analysis_filters(
            df_complete_asn,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="ESTIMATEDDELIVERY",
            client_column="CLIENT",
            year_filter=year_filter,
        )

        # Add business days difference column
        df_complete_asn = col.add_business_days_diff_column(
            df_complete_asn,
            new_column_name="DAYS_PROCESS",
            end_date_column="BOOKEDINCOMMENT",
            start_date_column="ESTIMATEDTIMETODOCK",
            fallback_start_date_column="ESTIMATEDDELIVERY",
        )

        # classify POREFERENCE as RETURN/NORMAL
        df_complete_asn = col.add_type_from_poreference_column(
            df_complete_asn,
            source_column="POREFERENCE",
            target_column="TYPE",
        )

        # Add on time status column using TYPE thresholds
        df_complete_asn = col.add_on_time_status_column(
            df_complete_asn,
            source_days_column="DAYS_PROCESS",
            target_column="ON_TIME",
            threshold_days=2,
            type_column="TYPE",
            thresholds_by_type={
                "NORMAL": 2,
                "RETURN": 7,
            },
        )

        # Format datetime columns to M/D/Y format to display in the UI
        df_asn_detail_view = col.format_datetime_columns(
            df_complete_asn,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINCOMMENT",
                "BOOKEDINDATE",
            ],
        )

        # Calculate count and sum to cards
        orders_compliance_summary = asn_analysis.calculate_poreference_on_time_summary(
            df_complete_asn,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )

    
        st.success("File loaded successfully")
        st.subheader("ASN Detail")
        st.dataframe(df_asn_detail_view, use_container_width=True)

    except Exception as error:
        st.error(f"Error loading file: {error}")


ui.section_title("Orders Compliance")
c1, c2, c3 = st.columns(3)

with c1:
    ui.total_orders_inbound_card(orders_compliance_summary["total_orders"])

with c2:
    ui.on_time_orders_card(
        orders_compliance_summary["on_time_pct"],
        orders_compliance_summary["on_time_orders"],
        orders_compliance_summary["total_orders"],
    )

with c3:
    ui.late_orders_card(
        orders_compliance_summary["late_pct"],
        orders_compliance_summary["late_orders"],
        orders_compliance_summary["total_orders"],
    )

ui.section_title("Order Quantities")
q1, q2, q3, q4 = st.columns(4)

with q1:
    ui.dispatch_total_card(
        "QUANTITY EXPECTED",
        format_number(orders_compliance_summary["quantity_expected"])
    )

with q2:
    ui.dispatch_total_card(
        "QUANTITY RECEIVED",
        format_number(orders_compliance_summary["quantity_received"])
    )

with q3:
    ui.dispatch_total_card(
        "QUANTITY PENDING",
        format_number(orders_compliance_summary["quantity_pending"])
    )

with q4:
    ui.dispatch_total_card(
        "LINES",
        format_number(orders_compliance_summary["total_lines"])
    )