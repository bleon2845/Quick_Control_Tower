# UPLOAD FRAMEWORKS ====================================================================
import streamlit as st # Import streamlit for the UI
import pandas as pd # Import pandas for data manipulation
import numpy as np # Import numpy for numerical operations
from services.api.asn_list import get_asn_dataframes # Import ASN API
from services.etl.mintsoft_asn_analytics_transform import load_analytics_dataframe
from services.inbound_asn_pipeline import (
    COLUMNS_RENAME_API as columns_rename_from_api,
    HISTORICAL_DATE_COLUMN,
    ON_TIME_THRESHOLDS_BY_TYPE as on_time_thresholds_by_type,
    transform_asn_detail_for_analytics,
)
from services.constants.asn_constants import ASN_DETAIL_RENAME_MAP # Import dictionary to rename columns in ASN Data
from services import columns as col # Import functions to modify columns in DataFrames
from services.transform import extract_asn_dataframes # Function to convert a dictionary to a DataFrame
from services import filters # Function to apply filters to the dataframe
from services import asn_analysis # Function to calculate KPIs and charts
from utils.formatters import format_number # Function to format numbers
import plotly.graph_objects as go # Function to create charts
from plotly.subplots import make_subplots # Function to create subplots
import utils.ui as ui # Import UI functions
from io import BytesIO # Import BytesIO for file handling
from services.loader import loader_csv, normalize_columns, validate_columns # Function to load tabular files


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


orders_compliance_summary = {
    "total_orders": 0,
    "on_time_orders": 0,
    "late_orders": 0,
    "on_time_pct": 0,
    "late_pct": 0,
    "quantity_expected": 0,
    "quantity_received": 0,
    "quantity_received_pct": 0,
    "quantity_pending": 0,
    "total_lines": 0,
}

orders_compliance_summary_by_type = {
    "NORMAL": orders_compliance_summary.copy(),
    "RETURN": orders_compliance_summary.copy(),
}

# Initialize empty dataframe
df_complete_asn = pd.DataFrame()
df_historical_asn = pd.DataFrame()

historical_reference_date_column = HISTORICAL_DATE_COLUMN

ui.section_title("DATA SOURCE")
if "asn_data_source" not in st.session_state:
    st.session_state["asn_data_source"] = "PostgreSQL"

selected_asn_source = st.radio(
    "Choose ASN source",
    ["PostgreSQL", "API", "Excel/CSV"],
    horizontal=True,
    key="asn_source_selector",
)

if st.button("Apply ASN source"):
    st.session_state["asn_data_source"] = selected_asn_source

st.caption(f"Current ASN source: {st.session_state['asn_data_source']}")

# CONNECT API ====================================================================
@st.cache_data(show_spinner="Loading ASN data from API...")
def load_asn():
    asn_data = get_asn_dataframes()

    return {
        "asn_detail": asn_data["asn_detail"].copy(),
        "asn_item_allocations": asn_data["asn_item_allocations"].copy(),
        "asn_item_namevalues": asn_data["asn_item_namevalues"].copy(),
    }

def _apply_inbound_sidebar_filters(df: pd.DataFrame, *, for_historical: bool) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    return filters.apply_analysis_filters(
        df,
        month_filter="All" if for_historical else month_filter,
        client_filter=client_filter,
        period_filter="All" if for_historical else period_filter,
        date_column=historical_reference_date_column,
        client_column="CLIENTSHORTNAME",
        year_filter=year_filter,
    )


@st.cache_data(show_spinner="Loading ASN analytics from PostgreSQL…")
def load_asn_from_postgres():
    return load_analytics_dataframe()


# TRANSFORM ASN — PostgreSQL (mintsoft_asn_analytics) =============================================
if st.session_state["asn_data_source"] == "PostgreSQL":
    try:
        df_complete_asn = load_asn_from_postgres()
        if df_complete_asn.empty:
            st.warning(
                "``mintsoft_asn_analytics`` está vacía. Ejecute: "
                "`python -m services.etl.sync_mintsoft_asn`"
            )
        else:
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
            df_historical_asn = _apply_inbound_sidebar_filters(df_complete_asn, for_historical=True)
            df_complete_asn = _apply_inbound_sidebar_filters(df_complete_asn, for_historical=False)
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
            orders_compliance_summary = asn_analysis.calculate_poreference_on_time_summary(
                df_complete_asn,
                order_column="POREFERENCE",
                status_column="ON_TIME",
                type_column="TYPE",
            )
            orders_compliance_summary_by_type = (
                asn_analysis.calculate_poreference_on_time_summary_by_type(
                    df_complete_asn,
                    order_column="POREFERENCE",
                    status_column="ON_TIME",
                    type_column="TYPE",
                )
            )
            st.success("ASN data loaded from PostgreSQL (mintsoft_asn_analytics)")
            st.subheader("ASN Detail")
            st.dataframe(df_asn_detail_view, use_container_width=True)
    except Exception as error:
        st.error(f"Error loading ASN from PostgreSQL: {error}")


# TRANSFORM ASN API DATAFRAMES ====================================================================
if st.session_state["asn_data_source"] == "API":
    try:
        asn_data = load_asn()

        df_asn_detail, df_allocations, df_namevalues = extract_asn_dataframes(asn_data)

        df_complete_asn = transform_asn_detail_for_analytics(df_asn_detail)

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

        # Historical trends should ignore Month/Period and use Year from main filters.
        # Build this dataset after ON_TIME is calculated.
        df_historical_asn = _apply_inbound_sidebar_filters(df_complete_asn, for_historical=True)
        df_complete_asn = _apply_inbound_sidebar_filters(df_complete_asn, for_historical=False)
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
        orders_compliance_summary_by_type = asn_analysis.calculate_poreference_on_time_summary_by_type(
            df_complete_asn,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )

        st.success("ASN data loaded successfully from API")

        st.subheader("ASN Detail")
        st.dataframe(df_asn_detail_view, use_container_width=True)

        #st.subheader("ASN Item Allocations")
        #st.dataframe(df_allocations, use_container_width=True)

        #st.subheader("ASN Item NameValues")
        #st.dataframe(df_namevalues, use_container_width=True)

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
        df_complete_asn = col.convert_api_datetime_columns_to_mdy(
            dataframe,
            [
                "ESTIMATEDDELIVERY",
                "ESTIMATEDTIMETODOCK",
                "WAREHOUSEBOOKEDDATE",
                "BOOKEDINDATE",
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
                "BOOKEDINDATE",
                "BOOKEDINCOMMENT",
            ],
        )

        historical_reference_date_column = "BOOKEDINCOMMENT"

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

        # Historical trends should ignore Month/Period and use Year from main filters.
        # Build this dataset after ON_TIME is calculated.
        df_historical_asn = filters.apply_analysis_filters(
            df_complete_asn,
            month_filter="All",
            client_filter=client_filter,
            period_filter="All",
            date_column="BOOKEDINCOMMENT",
            client_column="CLIENT",
            year_filter=year_filter,
        )

        # Apply main page filters (includes Month and Period for KPI sections).
        df_complete_asn = filters.apply_analysis_filters(
            df_complete_asn,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="BOOKEDINCOMMENT",
            client_column="CLIENT",
            year_filter=year_filter,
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

        # Calculate count and sum to cards by TYPE
        orders_compliance_summary_by_type = asn_analysis.calculate_poreference_on_time_summary_by_type(
            df_complete_asn,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )

        # Add received percentage column
        df_complete_asn = col.add_received_pct_column(
            df_complete_asn,
            expected_column="QUANTITYEXPECTED",
            received_column="QUANTITYBOOKED",
            target_column="RECEIVED_PCT",
            decimals=1,
            default_value=0,
        )
    
        st.success("File loaded successfully")
        st.subheader("ASN Detail")
        st.dataframe(df_asn_detail_view, use_container_width=True)

    except Exception as error:
        st.error(f"Error loading file: {error}")


# Funtion to render historical charts by type
def render_type_historical_charts(type_filter: str | None, key_suffix: str) -> None:
    st.markdown("#### Historical Trends")
    period_option = "Month"

    if df_historical_asn is None or df_historical_asn.empty:
        st.info("Load ASN data to visualize historical charts.")
        return

    df_for_tab = df_historical_asn.copy()
    if type_filter:
        df_for_tab["TYPE"] = df_for_tab["TYPE"].astype("string").str.upper().str.strip()
        df_for_tab = df_for_tab[df_for_tab["TYPE"] == str(type_filter).upper().strip()]

    # Reinforce date filters for chart consistency (axis must match selected filters).
    reference_dates = pd.to_datetime(df_for_tab[historical_reference_date_column], errors="coerce")
    df_for_tab = df_for_tab[reference_dates.notna()].copy()
    reference_dates = pd.to_datetime(df_for_tab[historical_reference_date_column], errors="coerce")

    if year_filter != "All":
        df_for_tab = df_for_tab[reference_dates.dt.year == int(year_filter)].copy()

    expected_received_df = asn_analysis.calculate_expected_vs_received_by_period(
        df_for_tab,
        date_column=historical_reference_date_column,
        expected_column="QUANTITYEXPECTED",
        received_column="QUANTITYBOOKED",
        period="month",
    )

    orders_period_df = asn_analysis.calculate_orders_on_time_by_period(
        df_for_tab,
        date_column=historical_reference_date_column,
        order_column="POREFERENCE",
        status_column="ON_TIME",
        period="month",
    )

    if expected_received_df.empty or orders_period_df.empty:
        st.info("No historical data available for the selected filters.")
        return

    # Normalize axis labels/order for exact period rendering.
    if period_option == "Month":
        expected_received_df["PERIOD_SORT"] = pd.PeriodIndex(expected_received_df["PERIOD"], freq="M").to_timestamp()
        orders_period_df["PERIOD_SORT"] = pd.PeriodIndex(orders_period_df["PERIOD"], freq="M").to_timestamp()
        expected_received_df["PERIOD_LABEL"] = expected_received_df["PERIOD_SORT"].dt.strftime("%b %Y")
        orders_period_df["PERIOD_LABEL"] = orders_period_df["PERIOD_SORT"].dt.strftime("%b %Y")
    elif period_option == "Week":
        exp_parts = expected_received_df["PERIOD"].str.extract(r"(?P<YEAR>\d{4})-W(?P<WEEK>\d{2})").astype(int)
        ord_parts = orders_period_df["PERIOD"].str.extract(r"(?P<YEAR>\d{4})-W(?P<WEEK>\d{2})").astype(int)
        expected_received_df["PERIOD_SORT"] = exp_parts["YEAR"] * 100 + exp_parts["WEEK"]
        orders_period_df["PERIOD_SORT"] = ord_parts["YEAR"] * 100 + ord_parts["WEEK"]
        expected_received_df["PERIOD_LABEL"] = "W" + exp_parts["WEEK"].astype(str).str.zfill(2) + " " + exp_parts["YEAR"].astype(str)
        orders_period_df["PERIOD_LABEL"] = "W" + ord_parts["WEEK"].astype(str).str.zfill(2) + " " + ord_parts["YEAR"].astype(str)
    else:
        expected_received_df["PERIOD_SORT"] = pd.to_datetime(expected_received_df["PERIOD"], errors="coerce")
        orders_period_df["PERIOD_SORT"] = pd.to_datetime(orders_period_df["PERIOD"], errors="coerce")
        expected_received_df["PERIOD_LABEL"] = expected_received_df["PERIOD_SORT"].dt.strftime("%d %b %Y")
        orders_period_df["PERIOD_LABEL"] = orders_period_df["PERIOD_SORT"].dt.strftime("%d %b %Y")

    expected_received_df = expected_received_df.sort_values("PERIOD_SORT").reset_index(drop=True)
    orders_period_df = orders_period_df.sort_values("PERIOD_SORT").reset_index(drop=True)

    expected_trend = expected_received_df["QUANTITY_EXPECTED"].rolling(window=3, min_periods=1).mean()
    received_trend = expected_received_df["QUANTITY_RECEIVED"].rolling(window=3, min_periods=1).mean()

    fig_expected_received = go.Figure()
    fig_expected_received.add_trace(
        go.Bar(
            x=expected_received_df["PERIOD_LABEL"],
            y=expected_received_df["QUANTITY_EXPECTED"],
            name="Quantity Expected",
            marker_color="#473B01",
            text=expected_received_df["QUANTITY_EXPECTED"].map(lambda value: f"{value:,.0f}"),
            textposition="outside",
            insidetextanchor="start",
            opacity=0.55,
        )
    )
    fig_expected_received.add_trace(
        go.Bar(
            x=expected_received_df["PERIOD_LABEL"],
            y=expected_received_df["QUANTITY_RECEIVED"],
            name="Quantity Received",
            marker_color="#FDD402",
            text=expected_received_df["QUANTITY_RECEIVED"].map(lambda value: f"{value:,.0f}"),
            textposition="inside",
            insidetextanchor="start",
            opacity=0.9,
        )
    )
    fig_expected_received.add_trace(
        go.Scatter(
            x=expected_received_df["PERIOD_LABEL"],
            y=expected_trend,
            mode="lines",
            name="Expected Trend",
            line=dict(color="#FFE96A", width=2, dash="dot"),
        )
    )
    fig_expected_received.add_trace(
        go.Scatter(
            x=expected_received_df["PERIOD_LABEL"],
            y=received_trend,
            mode="lines",
            name="Received Trend",
            line=dict(color="#B8B8B8", width=2, dash="dash"),
        )
    )
    fig_expected_received.update_layout(
        barmode="overlay",
        xaxis_title=f"{period_option}",
        yaxis_title="Units",
        legend_title="Metric",
        bargap=0.35,
        margin=dict(t=20, r=20, l=20, b=20),
    )
    st.plotly_chart(
        fig_expected_received,
        use_container_width=True,
        key=f"historical_expected_received_chart_{key_suffix}",
    )

    total_orders_trend = orders_period_df["TOTAL_ORDERS"].rolling(window=3, min_periods=1).mean()
    on_time_pct_trend = orders_period_df["ON_TIME_PCT"].rolling(window=3, min_periods=1).mean()

    fig_orders = make_subplots(specs=[[{"secondary_y": True}]])
    fig_orders.add_trace(
        go.Bar(
            x=orders_period_df["PERIOD_LABEL"],
            y=orders_period_df["TOTAL_ORDERS"],
            name="Total Orders",
            marker_color="#FDD402",
            text=orders_period_df["ON_TIME_ORDERS"].map(lambda value: f"{value:,.0f}"),
            textposition="inside",
            insidetextanchor="start",
            customdata=orders_period_df[["ON_TIME_ORDERS", "LATE_ORDERS", "ON_TIME_PCT"]].to_numpy(),
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Total Orders: %{y}<br>"
                "On Time Orders: %{customdata[0]}<br>"
                "Late Orders: %{customdata[1]}<br>"
                "On Time %: %{customdata[2]}%<extra></extra>"
            ),
        ),
        secondary_y=False,
    )
    fig_orders.add_trace(
        go.Scatter(
            x=orders_period_df["PERIOD_LABEL"],
            y=total_orders_trend,
            mode="lines",
            name="Orders Trend",
            line=dict(color="#B8B8B8", width=2, dash="dash"),
        ),
        secondary_y=False,
    )
    fig_orders.add_trace(
        go.Scatter(
            x=orders_period_df["PERIOD_LABEL"],
            y=orders_period_df["ON_TIME_PCT"],
            mode="lines+markers+text",
            name="On Time %",
            text=orders_period_df["ON_TIME_PCT"].map(lambda value: f"{value:.1f}%"),
            textposition="top center",
            textfont=dict(color="#A9FD02"),
            line=dict(color="#A9FD02", width=2),
            marker=dict(size=8),
            hovertemplate="<b>%{x}</b><br>On Time %: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )
    fig_orders.add_trace(
        go.Scatter(
            x=orders_period_df["PERIOD_LABEL"],
            y=on_time_pct_trend,
            mode="lines",
            name="On Time % Trend",
            line=dict(color="#FFE96A", width=2, dash="dot"),
            hovertemplate="<b>%{x}</b><br>On Time % Trend: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )
    fig_orders.update_layout(
        xaxis_title=f"{period_option}",
        yaxis_title="Orders",
        legend_title="Metric",
        margin=dict(t=20, r=20, l=20, b=20),
    )
    fig_orders.update_yaxes(title_text="Orders", secondary_y=False)
    fig_orders.update_yaxes(title_text="On Time %", secondary_y=True, range=[0, 100])
    st.plotly_chart(
        fig_orders,
        use_container_width=True,
        key=f"historical_orders_chart_{key_suffix}",
    )


ui.section_title("ORDERS BY TYPE")
type_total_tab, type_normal_tab, type_return_tab = st.tabs(["TOTAL", "NORMAL", "RETURN"])

with type_total_tab:
    st.markdown("#### Orders Compliance")
    t1, t2, t3 = st.columns(3)
    with t1:
        ui.total_orders_inbound_card(orders_compliance_summary["total_orders"])
    with t2:
        ui.on_time_orders_card(
            orders_compliance_summary["on_time_pct"],
            orders_compliance_summary["on_time_orders"],
            orders_compliance_summary["total_orders"],
        )
    with t3:
        ui.late_orders_card(
            orders_compliance_summary["late_pct"],
            orders_compliance_summary["late_orders"],
            orders_compliance_summary["total_orders"],
        )

    st.markdown("#### Orders Quantities")
    tq1, tq2, tq3, tq4, tq5 = st.columns(5)
    with tq1:
        ui.dispatch_total_card(
            "QUANTITY EXPECTED",
            format_number(orders_compliance_summary["quantity_expected"])
        )

    with tq2:
        ui.dispatch_total_card(
            "QUANTITY RECEIVED",
            format_number(orders_compliance_summary["quantity_received"])
        )
    with tq3:
        ui.dispatch_total_card(
            "QUANTITY PENDING",
            format_number(orders_compliance_summary["quantity_pending"])
        )
    with tq4:
        ui.dispatch_total_card(
            "LINES",
            format_number(orders_compliance_summary["total_lines"])
        )
    with tq5:
        ui.dispatch_total_card(
            "% QUANTITY RECEIVED",
            f"{orders_compliance_summary['quantity_received_pct']}%"
        )
    render_type_historical_charts(type_filter=None, key_suffix="total")


with type_normal_tab:
    st.markdown("#### Orders Compliance")
    n1, n2, n3 = st.columns(3)
    with n1:
        ui.total_orders_inbound_card(orders_compliance_summary_by_type["NORMAL"]["total_orders"])
    with n2:
        ui.on_time_orders_card(
            orders_compliance_summary_by_type["NORMAL"]["on_time_pct"],
            orders_compliance_summary_by_type["NORMAL"]["on_time_orders"],
            orders_compliance_summary_by_type["NORMAL"]["total_orders"],
        )
    with n3:
        ui.late_orders_card(
            orders_compliance_summary_by_type["NORMAL"]["late_pct"],
            orders_compliance_summary_by_type["NORMAL"]["late_orders"],
            orders_compliance_summary_by_type["NORMAL"]["total_orders"],
        )

    st.markdown("#### Orders Quantities")
    nq1, nq2, nq3, nq4, nq5 = st.columns(5)
    with nq1:
        ui.dispatch_total_card(
            "QUANTITY EXPECTED",
            format_number(orders_compliance_summary_by_type["NORMAL"]["quantity_expected"])
        )
    with nq2:
        ui.dispatch_total_card(
            "QUANTITY RECEIVED",
            format_number(orders_compliance_summary_by_type["NORMAL"]["quantity_received"])
        )
    with nq3:
        ui.dispatch_total_card(
            "QUANTITY PENDING",
            format_number(orders_compliance_summary_by_type["NORMAL"]["quantity_pending"])
        )
    with nq4:
        ui.dispatch_total_card(
            "LINES",
            format_number(orders_compliance_summary_by_type["NORMAL"]["total_lines"])
        )
    with nq5:
        ui.dispatch_total_card(
            "% QUANTITY RECEIVED",
            f"{orders_compliance_summary_by_type['NORMAL']['quantity_received_pct']}%"
        )
    render_type_historical_charts(type_filter="NORMAL", key_suffix="normal")

with type_return_tab:
    st.markdown("#### Orders Compliance")
    r1, r2, r3 = st.columns(3)
    with r1:
        ui.total_orders_inbound_card(orders_compliance_summary_by_type["RETURN"]["total_orders"])
    with r2:
        ui.on_time_orders_card(
            orders_compliance_summary_by_type["RETURN"]["on_time_pct"],
            orders_compliance_summary_by_type["RETURN"]["on_time_orders"],
            orders_compliance_summary_by_type["RETURN"]["total_orders"],
        )
    with r3:
        ui.late_orders_card(
            orders_compliance_summary_by_type["RETURN"]["late_pct"],
            orders_compliance_summary_by_type["RETURN"]["late_orders"],
            orders_compliance_summary_by_type["RETURN"]["total_orders"],
        )

    st.markdown("#### Orders Quantities")
    rq1, rq2, rq3, rq4, rq5 = st.columns(5)
    with rq1:
        ui.dispatch_total_card(
            "QUANTITY EXPECTED",
            format_number(orders_compliance_summary_by_type["RETURN"]["quantity_expected"])
        )
    with rq2:
        ui.dispatch_total_card(
            "QUANTITY RECEIVED",
            format_number(orders_compliance_summary_by_type["RETURN"]["quantity_received"])
        )
    with rq3:
        ui.dispatch_total_card(
            "QUANTITY PENDING",
            format_number(orders_compliance_summary_by_type["RETURN"]["quantity_pending"])
        )
    with rq4:
        ui.dispatch_total_card(
            "LINES",
            format_number(orders_compliance_summary_by_type["RETURN"]["total_lines"])
        )
    with rq5:
        ui.dispatch_total_card(
            "% QUANTITY RECEIVED",
            f"{orders_compliance_summary_by_type['RETURN']['quantity_received_pct']}%"
        )
    render_type_historical_charts(type_filter="RETURN", key_suffix="return")