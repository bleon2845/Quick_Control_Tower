# UPLOAD FRAMEWORKS ====================================================================
import streamlit as st
import pandas as pd
from services.etl.mintsoft_asn_analytics_transform import (
    get_analytics_client_options,
    get_analytics_refresh_token,
    load_analytics_dataframe,
)

from services.inbound_asn_pipeline import (
    HISTORICAL_DATE_COLUMN,
    transform_asn_detail_for_analytics,
)

from services import columns as col
from services.transform import extract_asn_dataframes
from services import filters
from services import asn_analysis
from services.kpi_measurement_help import (
    render_detail_table_section,
    render_inbound_measurement_panels,
    render_late_asn_table_section,
    render_top_received_products_section,
)
from utils.formatters import format_number
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import utils.ui as ui
from utils.auth import (
    client_user_restricted_data_source,
    enforce_client_filter,
    require_login,
    resolve_client_filter_options,
)

# PAGE CONFIG ====================================================================
st.set_page_config(
    page_title="Inbound KPIs | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
ui.apply_global_styles()

ui.page_header(
    title="Inbound KPI Dashboard",
    subtitle="Client-level visibility of inbound KPIs, on-time performance, and volume trends",
)

if "asn_data_source" not in st.session_state:
    st.session_state["asn_data_source"] = "PostgreSQL"


@st.cache_data(show_spinner="Loading ASN data from API...")
def load_asn():
    from services.api.asn_list import get_asn_dataframes

    asn_data = get_asn_dataframes()
    return {
        "asn_detail": asn_data["asn_detail"].copy(),
        "asn_item_allocations": asn_data["asn_item_allocations"].copy(),
        "asn_item_namevalues": asn_data["asn_item_namevalues"].copy(),
    }


@st.cache_data(show_spinner="Loading ASN analytics from PostgreSQL...")
def load_asn_from_postgres(refresh_token: str):
    return load_analytics_dataframe()


@st.cache_data(show_spinner=False, ttl=300)
def _cached_analytics_refresh_token():
    return get_analytics_refresh_token()


@st.cache_data(show_spinner=False, ttl=300)
def _cached_analytics_client_options(refresh_token: str):
    return get_analytics_client_options()


# SIDEBAR FILTERS ====================================================================
st.sidebar.markdown("### Filters")

_current_year = pd.Timestamp.now().year
_year_options = ["All"] + [str(y) for y in range(2020, _current_year + 2)]
year_filter = st.sidebar.selectbox(
    "Year",
    _year_options,
    index=0,
)

month_filter = st.sidebar.selectbox(
    "Month",
    ["All", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
)

period_filter = st.sidebar.selectbox(
    "Period",
    ["All", "Q1", "Q2", "Q3", "Q4"],
)

_pg_refresh_token = (
    _cached_analytics_refresh_token()
    if st.session_state["asn_data_source"] == "PostgreSQL"
    else "api"
)
_client_options = resolve_client_filter_options(
    _cached_analytics_client_options(_pg_refresh_token)
    if st.session_state["asn_data_source"] == "PostgreSQL"
    else ["All", "BENECASA", "LANDERS", "SALONIN"]
)
if len(_client_options) == 1:
    client_filter = _client_options[0]
    st.sidebar.text_input("Client", value=client_filter, disabled=True)
else:
    client_filter = st.sidebar.selectbox("Client", _client_options)
client_filter = enforce_client_filter(client_filter)

if st.sidebar.button("Refresh PostgreSQL data"):
    load_asn_from_postgres.clear()
    _cached_analytics_refresh_token.clear()
    _cached_analytics_client_options.clear()
    st.rerun()

if not client_user_restricted_data_source():
    with st.sidebar.expander("Data connection", expanded=False):
        st.caption(
            f"Active: **{st.session_state['asn_data_source']}** "
            "(PostgreSQL is the default connection)"
        )
        _source_options = ["PostgreSQL", "API Mintsoft"]
        _current_source = st.session_state["asn_data_source"]
        _source_index = 0 if _current_source == "PostgreSQL" else 1
        selected_asn_source = st.radio(
            "Connection type",
            _source_options,
            index=_source_index,
            key="asn_source_selector",
        )
        if st.button("Apply connection", key="apply_asn_connection"):
            mapped_source = "PostgreSQL" if selected_asn_source == "PostgreSQL" else "API"
            if mapped_source != st.session_state["asn_data_source"]:
                st.session_state["asn_data_source"] = mapped_source
                load_asn.clear()
                load_asn_from_postgres.clear()
                _cached_analytics_refresh_token.clear()
                _cached_analytics_client_options.clear()
                st.rerun()

DISPLAY_DATE_COLUMNS = [
    "ESTIMATEDDELIVERY",
    "ESTIMATEDTIMETODOCK",
    "WAREHOUSEBOOKEDDATE",
    "BOOKEDINDATE",
    "LASTUPDATED",
]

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

df_complete_asn = pd.DataFrame()
df_filtered_asn = pd.DataFrame()
df_historical_asn = pd.DataFrame()
df_asn_detail_view = pd.DataFrame()

historical_reference_date_column = HISTORICAL_DATE_COLUMN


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
        date_dayfirst=False,
    )


def _finalize_inbound_views(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """KPIs, gráficos y tabla ASN Detail usan los mismos filtros del sidebar."""
    df_historical = _apply_inbound_sidebar_filters(df, for_historical=True)
    df_filtered = _apply_inbound_sidebar_filters(df, for_historical=False)
    df_view = col.format_datetime_columns(df_filtered, DISPLAY_DATE_COLUMNS)
    return df_filtered, df_historical, df_view


# LOAD + TRANSFORM =================================================================
if st.session_state["asn_data_source"] == "PostgreSQL":
    try:
        df_raw = load_asn_from_postgres(_pg_refresh_token)
        if df_raw.empty:
            st.warning(
                "``mintsoft_asn_analytics`` is empty. Run: "
                "`python -m services.etl.sync_mintsoft_asn`"
            )
        else:
            df_all_asn = df_raw
            df_filtered_asn, df_historical_asn, df_asn_detail_view = _finalize_inbound_views(
                df_all_asn
            )
            orders_compliance_summary = asn_analysis.calculate_poreference_on_time_summary(
                df_filtered_asn,
                order_column="POREFERENCE",
                status_column="ON_TIME",
                type_column="TYPE",
            )
            orders_compliance_summary_by_type = (
                asn_analysis.calculate_poreference_on_time_summary_by_type(
                    df_filtered_asn,
                    order_column="POREFERENCE",
                    status_column="ON_TIME",
                    type_column="TYPE",
                )
            )
    except Exception as error:
        st.error(f"Error loading ASN from PostgreSQL: {error}")

elif st.session_state["asn_data_source"] == "API":
    try:
        asn_data = load_asn()
        df_asn_detail, _df_allocations, _df_namevalues = extract_asn_dataframes(asn_data)
        df_all_asn = transform_asn_detail_for_analytics(df_asn_detail)
        df_filtered_asn, df_historical_asn, df_asn_detail_view = _finalize_inbound_views(
            df_all_asn
        )
        orders_compliance_summary = asn_analysis.calculate_poreference_on_time_summary(
            df_filtered_asn,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )
        orders_compliance_summary_by_type = asn_analysis.calculate_poreference_on_time_summary_by_type(
            df_filtered_asn,
            order_column="POREFERENCE",
            status_column="ON_TIME",
            type_column="TYPE",
        )
    except Exception as error:
        st.error(f"Error loading ASN data: {error}")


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

    reference_dates = pd.to_datetime(
        df_for_tab[historical_reference_date_column], errors="coerce"
    )
    df_for_tab = df_for_tab[reference_dates.notna()].copy()
    reference_dates = pd.to_datetime(
        df_for_tab[historical_reference_date_column], errors="coerce"
    )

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

    if expected_received_df.empty:
        st.info("No historical data available for the selected filters.")
        return

    if period_option == "Month":
        expected_received_df["PERIOD_SORT"] = pd.PeriodIndex(
            expected_received_df["PERIOD"], freq="M"
        ).to_timestamp()
        expected_received_df["PERIOD_LABEL"] = expected_received_df["PERIOD_SORT"].dt.strftime(
            "%b %Y"
        )
        if not orders_period_df.empty:
            orders_period_df["PERIOD_SORT"] = pd.PeriodIndex(
                orders_period_df["PERIOD"], freq="M"
            ).to_timestamp()
            orders_period_df["PERIOD_LABEL"] = orders_period_df["PERIOD_SORT"].dt.strftime("%b %Y")
    else:
        expected_received_df["PERIOD_SORT"] = pd.to_datetime(
            expected_received_df["PERIOD"], errors="coerce"
        )
        expected_received_df["PERIOD_LABEL"] = expected_received_df["PERIOD_SORT"].dt.strftime(
            "%d %b %Y"
        )
        if not orders_period_df.empty:
            orders_period_df["PERIOD_SORT"] = pd.to_datetime(
                orders_period_df["PERIOD"], errors="coerce"
            )
            orders_period_df["PERIOD_LABEL"] = orders_period_df["PERIOD_SORT"].dt.strftime(
                "%d %b %Y"
            )

    expected_received_df = expected_received_df.sort_values("PERIOD_SORT").reset_index(drop=True)
    if not orders_period_df.empty:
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

    if orders_period_df.empty:
        st.info("No on-time order data for the selected filters (quantities chart above).")
    else:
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

    if df_filtered_asn is None or df_filtered_asn.empty:
        return

    df_tab_filtered = df_filtered_asn.copy()
    if type_filter and "TYPE" in df_tab_filtered.columns:
        df_tab_filtered["TYPE"] = (
            df_tab_filtered["TYPE"].astype("string").str.upper().str.strip()
        )
        df_tab_filtered = df_tab_filtered[
            df_tab_filtered["TYPE"] == str(type_filter).upper().strip()
        ]

    render_late_asn_table_section(
        df_tab_filtered,
        type_filter=None,
        key_suffix=key_suffix,
        date_columns=DISPLAY_DATE_COLUMNS,
    )
    render_top_received_products_section(
        df_tab_filtered,
        client_filter=client_filter,
        type_filter=None,
        key_suffix=key_suffix,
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

    render_inbound_measurement_panels(client_filter)

    st.markdown("#### Orders Quantities")
    tq1, tq2, tq3, tq4, tq5 = st.columns(5)
    with tq1:
        ui.dispatch_total_card(
            "QUANTITY EXPECTED",
            format_number(orders_compliance_summary["quantity_expected"]),
        )
    with tq2:
        ui.dispatch_total_card(
            "QUANTITY RECEIVED",
            format_number(orders_compliance_summary["quantity_received"]),
        )
    with tq3:
        ui.dispatch_total_card(
            "QUANTITY PENDING",
            format_number(orders_compliance_summary["quantity_pending"]),
        )
    with tq4:
        ui.dispatch_total_card(
            "LINES",
            format_number(orders_compliance_summary["total_lines"]),
        )
    with tq5:
        ui.dispatch_total_card(
            "% QUANTITY RECEIVED",
            f"{orders_compliance_summary['quantity_received_pct']}%",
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
            format_number(orders_compliance_summary_by_type["NORMAL"]["quantity_expected"]),
        )
    with nq2:
        ui.dispatch_total_card(
            "QUANTITY RECEIVED",
            format_number(orders_compliance_summary_by_type["NORMAL"]["quantity_received"]),
        )
    with nq3:
        ui.dispatch_total_card(
            "QUANTITY PENDING",
            format_number(orders_compliance_summary_by_type["NORMAL"]["quantity_pending"]),
        )
    with nq4:
        ui.dispatch_total_card(
            "LINES",
            format_number(orders_compliance_summary_by_type["NORMAL"]["total_lines"]),
        )
    with nq5:
        ui.dispatch_total_card(
            "% QUANTITY RECEIVED",
            f"{orders_compliance_summary_by_type['NORMAL']['quantity_received_pct']}%",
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
            format_number(orders_compliance_summary_by_type["RETURN"]["quantity_expected"]),
        )
    with rq2:
        ui.dispatch_total_card(
            "QUANTITY RECEIVED",
            format_number(orders_compliance_summary_by_type["RETURN"]["quantity_received"]),
        )
    with rq3:
        ui.dispatch_total_card(
            "QUANTITY PENDING",
            format_number(orders_compliance_summary_by_type["RETURN"]["quantity_pending"]),
        )
    with rq4:
        ui.dispatch_total_card(
            "LINES",
            format_number(orders_compliance_summary_by_type["RETURN"]["total_lines"]),
        )
    with rq5:
        ui.dispatch_total_card(
            "% QUANTITY RECEIVED",
            f"{orders_compliance_summary_by_type['RETURN']['quantity_received_pct']}%",
        )
    render_type_historical_charts(type_filter="RETURN", key_suffix="return")

render_detail_table_section(
    df_asn_detail_view,
    section_title="ASN Detail",
    download_filename="asn_detail_report.csv",
    session_key="inbound_asn_detail",
    download_key="download_asn_detail",
)
