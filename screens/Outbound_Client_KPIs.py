# UPLOAD FRAMEWORKS =============================================================
import pandas as pd
import streamlit as st
import utils.ui as ui
from utils.auth import (
    client_user_restricted_data_source,
    enforce_client_filter,
    require_login,
    resolve_client_filter_options,
)
from services.constants.outbound_constants import HISTORICAL_DATE_COLUMN
from services.etl.mintsoft_orders_analytics_transform import (
    get_analytics_client_options,
    get_analytics_refresh_token,
    load_analytics_dataframe,
)
from services.outbound_orders_pipeline import transform_orders_detail_for_analytics
from services.transform import extract_orders_dataframes
from services import filters
from services import out_analysis
from services.kpi_measurement_help import (
    render_detail_table_section,
    render_late_cutoff_orders_table_section,
    render_late_ontime_orders_table_section,
    render_outbound_measurement_panels,
)


def build_orders_detail_export_view(df: pd.DataFrame) -> pd.DataFrame:
    """Datetime columns as MM/DD/YYYY HH:MM for display and CSV export."""
    view_df = df.copy()
    datetime_columns = [
        "ATNEWDATE",
        "ORDERDATE",
        "DESPATCHDATE",
        "REQUIREDDESPATCHDATE",
        "PICKINGSTARTTIME",
        "PICKINGFINISHTIME",
        "PICKINGFINISHTIME_EFFECTIVE",
        "START_REFERENCE_DATE",
    ]
    for datetime_col in datetime_columns:
        if datetime_col in view_df.columns:
            parsed_series = pd.to_datetime(view_df[datetime_col], errors="coerce")
            view_df[datetime_col] = parsed_series.dt.strftime("%m/%d/%Y %H:%M").fillna("")
    return view_df


# PAGE CONFIG ====================================================================
st.set_page_config(
    page_title="Outbound KPIs | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
ui.apply_global_styles()

ui.page_header(
    title="Outbound KPI Dashboard",
    subtitle="Client-level visibility of Outbound KPIs, on-time performance, and volume trends",
)

if "orders_data_source" not in st.session_state:
    st.session_state["orders_data_source"] = "PostgreSQL"


@st.cache_data(show_spinner="Loading Orders data from API...")
def load_orders():
    from services.api.orders_list import get_orders_dataframes

    orders_data = get_orders_dataframes(endpoint="/api/Order/List")
    return {
        "orders_header": orders_data["orders_header"].copy(),
        "orders_detail": orders_data["orders_detail"].copy(),
        "order_namevalues": orders_data["order_namevalues"].copy(),
        "order_item_namevalues": orders_data["order_item_namevalues"].copy(),
    }


@st.cache_data(show_spinner="Loading Orders analytics from PostgreSQL...")
def load_orders_from_postgres(refresh_token: str):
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
year_filter = st.sidebar.selectbox("Year", _year_options)

month_filter = st.sidebar.selectbox(
    "Month",
    [
        "All",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
)

period_filter = st.sidebar.selectbox("Period", ["All", "Q1", "Q2", "Q3", "Q4"])

_pg_refresh_token = (
    _cached_analytics_refresh_token()
    if st.session_state["orders_data_source"] == "PostgreSQL"
    else "api"
)
_client_options = resolve_client_filter_options(
    _cached_analytics_client_options(_pg_refresh_token)
    if st.session_state["orders_data_source"] == "PostgreSQL"
    else ["All", "BENECASA", "LANDERS", "SALONIN"]
)
if len(_client_options) == 1:
    client_filter = _client_options[0]
    st.sidebar.text_input("Client", value=client_filter, disabled=True)
else:
    client_filter = st.sidebar.selectbox("Client", _client_options)
client_filter = enforce_client_filter(client_filter)

if st.sidebar.button("Refresh PostgreSQL data"):
    load_orders_from_postgres.clear()
    _cached_analytics_refresh_token.clear()
    _cached_analytics_client_options.clear()
    st.rerun()

if not client_user_restricted_data_source():
    with st.sidebar.expander("Data connection", expanded=False):
        st.caption(
            f"Active: **{st.session_state['orders_data_source']}** "
            "(PostgreSQL is the default connection)"
        )
        _source_options = ["PostgreSQL", "API Mintsoft"]
        _current_source = st.session_state["orders_data_source"]
        _source_index = 0 if _current_source == "PostgreSQL" else 1
        selected_orders_source = st.radio(
            "Connection type",
            _source_options,
            index=_source_index,
            key="orders_source_selector",
        )
        if st.button("Apply connection", key="apply_orders_connection"):
            mapped_source = "PostgreSQL" if selected_orders_source == "PostgreSQL" else "API"
            if mapped_source != st.session_state["orders_data_source"]:
                st.session_state["orders_data_source"] = mapped_source
                load_orders.clear()
                load_orders_from_postgres.clear()
                _cached_analytics_refresh_token.clear()
                _cached_analytics_client_options.clear()
                st.rerun()

historical_reference_date_column = HISTORICAL_DATE_COLUMN

orders_compliance_summary = {
    "total_orders": 0,
    "on_time_orders": 0,
    "late_orders": 0,
    "on_time_pct": 0,
    "late_pct": 0,
    "cutoff_on_time_orders": 0,
    "cutoff_late_orders": 0,
    "cutoff_on_time_pct": 0,
    "cutoff_late_pct": 0,
    "total_lines": 0,
    "avg_lines_per_order": 0,
    "total_quantity": 0,
    "avg_quantity_per_order": 0,
}

process_metrics = {
    "time_start_operation": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
    "time_picking": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
    "time_stage": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
    "time_process_complete": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
}

df_complete_orders = pd.DataFrame()
df_before_sidebar_time_filters = pd.DataFrame()
df_outbound_monthly_chart = pd.DataFrame()
df_outbound_volume_trends = pd.DataFrame()
df_orders_detail_view = pd.DataFrame()


def _compute_outbound_kpis(df: pd.DataFrame) -> None:
    global orders_compliance_summary, process_metrics
    if df is None or df.empty:
        return
    orders_compliance_summary = out_analysis.calculate_despatched_ontime_summary(
        df,
        order_column="ORDERNUMBER",
        status_column="ORDER_STATUS_NAME",
        ontime_column="ONTIME",
        quantity_column="ITEM_QUANTITY",
        despatched_value="DESPATCHED",
    )
    process_metrics = out_analysis.calculate_outbound_process_time_summary(
        df,
        status_column="ORDER_STATUS_NAME",
        despatched_value="DESPATCHED",
        start_operation_days_column="TIMESTARTPICKING_DAYS",
        start_operation_hours_column="TIMESTARTPICKING_HOURS",
        picking_days_column="TOTALTIMEPICKING_DAYS",
        picking_hours_column="TOTALTIMEPICKING_HOURS",
        stage_days_column="TIMESTAGE_DAYS",
        stage_hours_column="TIMESTAGE_HOURS",
        process_days_column="PROCESSCOMPLETE_DAYS",
        process_hours_column="PROCESSCOMPLETE_HOURS",
    )


def _finalize_outbound_views(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """KPIs, gráficos y tabla de detalle usan los mismos filtros del sidebar (año, mes, periodo, cliente)."""
    global df_complete_orders, df_before_sidebar_time_filters
    global df_outbound_monthly_chart, df_outbound_volume_trends

    df_before_sidebar_time_filters = df.copy()

    df_complete_orders = filters.apply_analysis_filters(
        df,
        month_filter=month_filter,
        client_filter=client_filter,
        period_filter=period_filter,
        date_column=historical_reference_date_column,
        client_column="CLIENTSHORTNAME",
        year_filter=year_filter,
    )

    df_outbound_monthly_chart = filters.apply_analysis_filters(
        df_before_sidebar_time_filters,
        month_filter="All",
        client_filter=client_filter,
        period_filter="All",
        date_column=historical_reference_date_column,
        client_column="CLIENTSHORTNAME",
        year_filter=year_filter,
    )

    df_outbound_volume_trends = filters.apply_analysis_filters(
        df_before_sidebar_time_filters,
        month_filter="All",
        client_filter=client_filter,
        period_filter=period_filter,
        date_column=historical_reference_date_column,
        client_column="CLIENTSHORTNAME",
        year_filter=year_filter,
    )

    df_view = build_orders_detail_export_view(df_complete_orders)
    return df_complete_orders, df_outbound_monthly_chart, df_outbound_volume_trends, df_view


# LOAD + TRANSFORM =================================================================
if st.session_state["orders_data_source"] == "PostgreSQL":
    try:
        df_raw = load_orders_from_postgres(_pg_refresh_token)
        if df_raw.empty:
            st.warning(
                "``mintsoft_orders_analytics`` is empty. Run: "
                "`python -m services.etl.sync_mintsoft_orders`"
            )
        else:
            (
                df_complete_orders,
                df_outbound_monthly_chart,
                df_outbound_volume_trends,
                df_orders_detail_view,
            ) = _finalize_outbound_views(df_raw)
            _compute_outbound_kpis(df_complete_orders)
    except Exception as error:
        st.error(f"Error loading Orders from PostgreSQL: {error}")

elif st.session_state["orders_data_source"] == "API":
    try:
        orders_data = load_orders()
        (
            _df_orders_header,
            df_orders_detail,
            df_order_namevalues,
            _df_order_item_namevalues,
        ) = extract_orders_dataframes(orders_data)
        df_all_orders = transform_orders_detail_for_analytics(
            df_orders_detail,
            df_order_namevalues,
        )
        (
            df_complete_orders,
            df_outbound_monthly_chart,
            df_outbound_volume_trends,
            df_orders_detail_view,
        ) = _finalize_outbound_views(df_all_orders)
        _compute_outbound_kpis(df_complete_orders)
    except Exception as error:
        st.error(f"Error loading Orders data: {error}")

# ORDERS COMPLIANCE ====================================================================
ui.section_title("ORDERS COMPLIANCE")
if client_filter == "LANDERS":
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        ui.total_orders_outbound_card(f"{orders_compliance_summary['total_orders']:,}")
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
    with c4:
        ui.on_time_cutoff_orders_card(
            orders_compliance_summary["cutoff_on_time_pct"],
            orders_compliance_summary["cutoff_on_time_orders"],
            orders_compliance_summary["total_orders"],
        )
    with c5:
        ui.late_cutoff_orders_card(
            orders_compliance_summary["cutoff_late_pct"],
            orders_compliance_summary["cutoff_late_orders"],
            orders_compliance_summary["total_orders"],
        )
else:
    c1, c2, c3 = st.columns(3)
    with c1:
        ui.total_orders_outbound_card(f"{orders_compliance_summary['total_orders']:,}")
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

render_outbound_measurement_panels(client_filter)

ui.section_title("ORDERS LINES & QUANTITY")
q1, q2, q3, q4 = st.columns(4)
with q1:
    ui.dispatch_total_card("TOTAL LINES", f"{orders_compliance_summary['total_lines']:,}")
with q2:
    ui.dispatch_total_card("AVG LINES / ORDER", f"{orders_compliance_summary['avg_lines_per_order']}")
with q3:
    ui.dispatch_total_card(
        "TOTAL QUANTITY",
        f"{int(orders_compliance_summary['total_quantity']):,}",
    )
with q4:
    ui.dispatch_total_card("AVG QUANTITY / ORDER", f"{orders_compliance_summary['avg_quantity_per_order']}")

# VALUE STREAM MAP ====================================================================
ui.section_title("VALUE STREAM MAP")
ui.value_stream_map_outbound_card(
    time_start_operation=process_metrics["time_start_operation"],
    time_picking=process_metrics["time_picking"],
    time_stage=process_metrics["time_stage"],
    time_process_complete=process_metrics["time_process_complete"],
)

# MONTHLY DESPATCHED ORDERS & ON-TIME % ====================================================================
ui.section_title("MONTHLY DESPATCHED ORDERS & ON-TIME %")
if not df_outbound_monthly_chart.empty:
    monthly_despatched_fig = out_analysis.build_monthly_despatched_ontime_bar_chart(
        df_outbound_monthly_chart,
    )
    st.plotly_chart(monthly_despatched_fig, use_container_width=True, key="monthly_despatched_ontime_main")
else:
    st.caption(
        "Load orders from PostgreSQL or the API to see monthly DESPATCHED volume, "
        "On Time % (line), trend line, and detailed hover on each bar."
    )

if not df_complete_orders.empty:
    render_late_ontime_orders_table_section(df_complete_orders)
    render_late_cutoff_orders_table_section(df_complete_orders)

# DESPATCHED ORDERS BY CHANNEL (PIE) ====================================================================
ui.section_title("DESPATCHED ORDERS BY CHANNEL")
if not df_complete_orders.empty:
    channel_pie_fig = out_analysis.build_despatched_channel_share_pie(
        df_complete_orders,
        order_column="ORDERNUMBER",
        channel_column="CHANNEL_NAME",
        despatched_value="DESPATCHED",
    )
    st.plotly_chart(channel_pie_fig, use_container_width=True, key="despatched_channel_pie")
else:
    st.caption("Load data to see DESPATCHED order mix by channel.")

# OUTBOUND VOLUME TRENDS (monthly grouping only) ==========================================
ui.section_title("OUTBOUND VOLUME TRENDS")
if not df_outbound_volume_trends.empty:
    volume_charts = out_analysis.build_outbound_volume_trend_charts(
        df_outbound_volume_trends,
        period_group="Month",
        order_column="ORDERNUMBER",
        date_column="DESPATCHDATE",
        quantity_column="ITEM_QUANTITY",
        ontime_column="ONTIME",
        despatched_value="DESPATCHED",
    )
    v1, v2, v3 = st.columns(3)
    with v1:
        st.plotly_chart(
            volume_charts["units"],
            use_container_width=True,
            key="out_vol_month_units",
        )
    with v2:
        st.plotly_chart(
            volume_charts["orders"],
            use_container_width=True,
            key="out_vol_month_orders",
        )
    with v3:
        st.plotly_chart(
            volume_charts["lines"],
            use_container_width=True,
            key="out_vol_month_lines",
        )
else:
    st.caption(
        "Load data to display Units, Orders and Lines volume trends by month "
        "(Year, Period, and Client filters apply; Month filter does not)."
    )

# WEEKDAY ORDER ACTIVITY ====================================================================
ui.section_title("WEEKDAY ORDER ACTIVITY")
if not df_complete_orders.empty:
    weekday_charts = out_analysis.build_outbound_weekday_charts(
        df_complete_orders,
        order_column="ORDERNUMBER",
        order_date_column="ORDERDATE",
        despatch_date_column="DESPATCHDATE",
        ontime_column="ONTIME",
        despatched_value="DESPATCHED",
    )
    w1, w2 = st.columns(2)
    with w1:
        st.plotly_chart(
            weekday_charts["created_by_weekday"],
            use_container_width=True,
            key="weekday_created",
        )
    with w2:
        st.plotly_chart(
            weekday_charts["despatched_by_weekday"],
            use_container_width=True,
            key="weekday_despatched",
        )
else:
    st.caption("Load data to display created and despatched orders by weekday.")

# TOP 10 CLIENTS (LANDERS only) & TOP 10 POINTS OF SALE (always) ==========================
ui.section_title("TOP 10 CLIENTS & POINTS OF SALE")
if not df_complete_orders.empty:
    top_pos_fig = out_analysis.build_top10_pos_orders_items_chart(
        df_complete_orders,
        order_column="ORDERNUMBER",
        pos_column="COMPANYNAME",
        despatch_date_column="DESPATCHDATE",
        quantity_column="ITEM_QUANTITY",
        ontime_column="ONTIME",
        despatched_value="DESPATCHED",
    )
    if client_filter == "LANDERS":
        top_clients_fig = out_analysis.build_top10_clients_orders_items_chart(
            df_complete_orders,
            order_column="ORDERNUMBER",
            client_column="FIRSTNAME",
            despatch_date_column="DESPATCHDATE",
            quantity_column="ITEM_QUANTITY",
            ontime_column="ONTIME",
            despatched_value="DESPATCHED",
        )
        st.plotly_chart(
            top_clients_fig,
            use_container_width=True,
            key="top10_clients_landers",
        )
        st.plotly_chart(
            top_pos_fig,
            use_container_width=True,
            key="top10_pos_landers",
        )
    else:
        st.plotly_chart(
            top_pos_fig,
            use_container_width=True,
            key="top10_pos_all_clients",
        )
        st.caption("Top 10 **Clients** appears when the sidebar client filter is **LANDERS**.")
else:
    st.caption("Load data to display top 10 points of sale (and top 10 clients when LANDERS is selected).")

render_detail_table_section(
    df_orders_detail_view,
    section_title="Orders Detail",
    download_filename="orders_detail_report.csv",
    session_key="outbound_orders_detail",
    download_key="download_orders_detail",
)
