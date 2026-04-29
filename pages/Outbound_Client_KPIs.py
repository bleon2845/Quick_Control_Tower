# UPLOAD FRAMEWORKS =============================================================
import pandas as pd # Import pandas for data manipulation
import streamlit as st # Import streamlit for the UI
from services.loader import loader_csv, normalize_columns, validate_columns # Function to load tabular files
from io import BytesIO # Import BytesIO for file handling
import utils.ui as ui # Import UI functions
from services.api.orders_list import get_orders_dataframes # Import Orders List API
from services.transform import extract_orders_dataframes # Function to convert a dictionary to a DataFrame
from services import columns as col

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
page_title="Outbound KPIs | Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

ui.apply_global_styles()
ui.render_sidebar_brand()

ui.page_header(
    title="Outbound KPI Dashboard",
    subtitle="Client-level visibility of Outbound KPIs, on-time performance, and volume trends",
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

# DATA SOURCE ====================================================================
ui.section_title("DATA SOURCE")
if "orders_data_source" not in st.session_state:
    st.session_state["orders_data_source"] = "API"

selected_orders_source = st.radio(
    "Choose Orders source",
    ["API", "Excel/CSV"],
    horizontal=True,
    key="orders_source_selector",
)

if st.button("Apply Orders source"):
    st.session_state["orders_data_source"] = selected_orders_source

st.caption(f"Current Orders source: {st.session_state['orders_data_source']}")

# CONNECT API ====================================================================
@st.cache_data(show_spinner="Loading Orders data from API...")
def load_orders():
    orders_data = get_orders_dataframes(endpoint="/api/Order/List")

    return {
        "orders_header": orders_data["orders_header"].copy(),
        "orders_detail": orders_data["orders_detail"].copy(),
        "order_namevalues": orders_data["order_namevalues"].copy(),
        "order_item_namevalues": orders_data["order_item_namevalues"].copy(),
    }




# TRANSFORM ORDERS API DATAFRAMES ====================================================================
if st.session_state["orders_data_source"] == "API":
    try:
        orders_data = load_orders()

        df_orders_header, df_orders_detail, df_order_namevalues, df_order_item_namevalues = extract_orders_dataframes(orders_data)


        df_complete_orders = df_orders_detail.copy()
        df_complete_orders = col.delete_columns(df_complete_orders, ["CLIENT_CODE", "EXTERNALORDERREFERENCE", "SLAWARNINGDATE", "ADDRESS3",
        "PHONE", "MOBILE","EMAIL", "COUNTRYID", "COUNTRY_LASTUPDATED", "COUNTRY_LASTUPDATEDBYUSER", "GIFTMESSAGES","DELIVERYNOTES", "VATNUMBER",
        "EORINUMBER","UKIMSNUMBER","RFCNUMBER","PIDNUMBER","ORDERSTATUSID","NUMBEROFPARCELS","PART","NUMBEROFPARTS","COURIERSERVICETYPEID",
        "COURIERSERVICEID","PIIREMOVED","WAREHOUSE_CODE","CHANNELID","CHANNEL_ACTIVE","CHANNEL_CLIENTID","CHANNEL_ID","CHANNEL_LASTUPDATED",
        "CHANNEL_LASTUPDATEDBYUSER","CURRENCYID","CURRENCY_CODE","CURRENCY_ID","CURRENCY_LASTUPDATED","CURRENCY_LASTUPDATEDBYUSER",
        "RECIPIENTTYPE","TAGS","SOURCEORDERDATE", "_REQUESTED_CLIENT_ID","TOTALITEMS","ITEM_PRODUCTID","ITEM_SOURCELINESUBTOTAL",
        "ITEM_SOURCELINETOTALTAX","ITEM_SOURCELINETOTALDISCOUNT","ITEM_SOURCELINETOTAL","ITEM_ID"])
        
        df_status_orders = df_order_namevalues.copy()
        df_status_orders = col.rename_columns(df_status_orders, {
            "ORDER_NUMBER": "ORDERNUMBER"})
        df_complete_orders = col.add_order_namevalue_columns(
            df_complete_orders,
            df_status_orders,
            target_names=[
                "DespatchByUser",
                "PickingFinishTime",
                "PickingStartTime",
                "PickingType",
                "PickingUser",
                "SourceCourierServiceName",
            ],
            order_column="ORDERNUMBER",
            name_column="NAME",
            value_column="VALUE",
        )

        
        st.success("Orders data loaded successfully from API")

        st.subheader("Orders API")
        st.dataframe(orders_data["orders_detail"], use_container_width=True)

        st.subheader("Orders Detail")
        st.dataframe(df_complete_orders, use_container_width=True)

        st.subheader("Order NameValues")
        st.dataframe(orders_data["order_namevalues"], use_container_width=True)

        st.subheader("Order Item NameValues")
        st.dataframe(orders_data["order_item_namevalues"], use_container_width=True)

    except Exception as error:
        st.error(f"Error loading Orders data: {error}")



