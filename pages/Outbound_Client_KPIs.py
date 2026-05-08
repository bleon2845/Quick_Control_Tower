# UPLOAD FRAMEWORKS =============================================================
import pandas as pd # Import pandas for data manipulation
import numpy as np
import streamlit as st # Import streamlit for the UI
from services.loader import loader_csv, normalize_columns, validate_columns # Function to load tabular files
from io import BytesIO # Import BytesIO for file handling
import utils.ui as ui # Import UI functions
from services.api.orders_list import get_orders_dataframes # Import Orders List API
from services.transform import extract_orders_dataframes # Function to convert a dictionary to a DataFrame
from services import columns as col
from services import filters # Import Filters functions
from services import out_analysis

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


# Build a friendly date-time view for screen and report downloads.
def build_orders_detail_export_view(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return a copy of orders detail with datetime columns formatted as MM/DD/YYYY HH:MM
    for human-friendly visualization and report downloads.
    """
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

# VARIABLES ====================================================================

# Order Status Name Values
NAME_ORDER_STATUS = {
    1: "NEW",
    2: "PRINTED",
    3: "CANCELLED",
    4: "DESPATCHED",
    5: "INVOICED",
    6: "INVOICEFAILED",
    7: "HOLDING",
    8: "FAILED",
    9: "ONBACKORDER",
    10: "AWAITINGCONFIRMATION",
    11: "AWAITINGDOCUMENTATION",
    12: "AWAITINGPAYMENT",
    13: "QUERYRAISED",
    14: "PACKANDHOLD",
    15: "AWAITINGPICKING",
    16: "PICKINGSTARTED",
    17: "PICKED",
    18: "FRAUDRISK",
    19: "PICKINGSKIPPED",
    20: "PACKED",
    21: "AWAITINGREPLEN",
    22: "PROCESSING",
    23: "REBINNED"
}

# US Holidays
us_holidays = [
    # 2026
    "01/01/2026", "01/19/2026", "02/16/2026", "05/25/2026", "06/19/2026",
    "07/03/2026", "09/07/2026", "10/12/2026", "11/11/2026", "11/26/2026", "12/25/2026",

    # 2027
    "01/01/2027", "01/18/2027", "02/15/2027", "05/31/2027", "06/18/2027",
    "07/05/2027", "09/06/2027", "10/11/2027", "11/11/2027", "11/25/2027", "12/24/2027",

    # 2028
    "12/31/2027", "01/17/2028", "02/21/2028", "05/29/2028", "06/19/2028",
    "07/04/2028", "09/04/2028", "10/09/2028", "11/10/2028", "11/23/2028", "12/25/2028",

    # 2029
    "01/01/2029", "01/15/2029", "02/19/2029", "05/28/2029", "06/19/2029",
    "07/04/2029", "09/03/2029", "10/08/2029", "11/12/2029", "11/22/2029", "12/25/2029",

    # 2030
    "01/01/2030", "01/21/2030", "02/18/2030", "05/27/2030", "06/19/2030",
    "07/04/2030", "09/02/2030", "10/14/2030", "11/11/2030", "11/28/2030", "12/25/2030"
]

# ID Shortname Dictionary
id_shortname_dict = {
    48: "FOCO",
    30: "ABC COCINAS",
    35: "AI-RLB RETURN",
    34: "AIT WORDWIDE",
    10: "AJW",
    43: "ALICO",
    6: "ALONSO FORWAR",
    20: "ARGUS FOOD",
    32: "ARMAT",
    29: "BALTECO USA LLC",
    21: "BEYOND",
    49: "BRONCA",
    26: "CFS3PL",
    36: "CAPRICORN LOGISTICS INC",
    4: "CORDIALSA",
    58: "HITT",
    41: "DSV AIR & SEA INC",
    24: "EASY BUY INTERNATIONAL CORP",
    31: "EAZY BUY INTERNATIONAL",
    22: "EAZYCLICK",
    40: "EFL GLOABL LLC",
    18: "EXIMCARGO",
    38: "GGB SOLUTIONS LLC",
    51: "HIIT",
    47: "MCL",
    7: "INTERNATIONAL 3PL",
    28: "JANEL GROUP INC",
    12: "JUANVALDEZ",
    8: "KD NUTRA",
    57: "KERAMER",
    42: "LANDERS",
    37: "LUCAS FROZEN",
    14: "MAERSK",
    25: "MICMAC",
    46: "MS TRADING LLC",
    55: "New_Test",
    17: "NFCGC",
    13: "NOATUM",
    27: "OVERSEAS NVOCC CORP",
    53: "PARKING",
    16: "PLS",
    44: "PRIMO",
    5: "RICOH",
    45: "SALONIN",
    50: "SAYTEA",
    52: "BENECASA",
    33: "SIMONAS HOME",
    15: "CLICKEAT",
    3: "TEST CLIENT",
    56: "TEST_RECAMIER",
    11: "TRUSTSEAL",
    39: "TSJ LOGISTICS",
    19: "UNISTAR",
    23: "URBANIK",
    9: "VELABODY",
    54: "VIBEFARMA"
}

# ONTIME Rules by Client
ontime_rules_by_client = {
    "LANDERS": {
        "type": "landers_required_or_cutoff",
        "required_date_column": "REQUIREDDESPATCHDATE",
        "evaluation_datetime_column": "PICKINGFINISHTIME_EFFECTIVE",
        "despatch_date_column": "DESPATCHDATE",
        "cutoff_hour": 18,
        # REQUIRED date must be met and picking finish hour must be before cutoff.
        "inclusive_required_comparison": True,
    },
    "BENECASA": {
        "type": "max_days",
        "source_days_column": "TIMECREATIONUNTILPACKED_DAYS",
        "max_days": 2,
    },
}

# Orders Compliance Summary 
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

# Process Metrics
process_metrics = {
    "time_start_operation": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
    "time_picking": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
    "time_stage": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
    "time_process_complete": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
}

# Latest successfully loaded orders (API or upload); used for charts downstream.
df_complete_orders = None
# Full dataset before month/quarter sidebar filters (still reflects year + client filters).
df_before_sidebar_time_filters = None
df_outbound_monthly_chart = None
# Volume trends: Year + Period + Client only (month filter does not apply).
df_outbound_volume_trends = None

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

        # Create a copy of the orders_detail dataframe
        df_complete_orders = df_orders_detail.copy()

        # Delete columns that are not needed for the charts
        df_complete_orders = col.delete_columns(df_complete_orders, ["CLIENT_CODE", "EXTERNALORDERREFERENCE", "SLAWARNINGDATE", "ADDRESS3",
        "PHONE", "MOBILE","EMAIL", "COUNTRYID", "COUNTRY_LASTUPDATED", "COUNTRY_LASTUPDATEDBYUSER", "GIFTMESSAGES","DELIVERYNOTES", "VATNUMBER",
        "EORINUMBER","UKIMSNUMBER","RFCNUMBER","PIDNUMBER","NUMBEROFPARCELS","PART","NUMBEROFPARTS","COURIERSERVICETYPEID",
        "COURIERSERVICEID","PIIREMOVED","WAREHOUSE_CODE","CHANNELID","CHANNEL_ACTIVE","CHANNEL_CLIENTID","CHANNEL_ID","CHANNEL_LASTUPDATED",
        "CHANNEL_LASTUPDATEDBYUSER","CURRENCYID","CURRENCY_CODE","CURRENCY_ID","CURRENCY_LASTUPDATED","CURRENCY_LASTUPDATEDBYUSER",
        "RECIPIENTTYPE","TAGS","SOURCEORDERDATE", "_REQUESTED_CLIENT_ID","TOTALITEMS","ITEM_PRODUCTID","ITEM_SOURCELINESUBTOTAL",
        "ITEM_SOURCELINETOTALTAX","ITEM_SOURCELINETOTALDISCOUNT","ITEM_SOURCELINETOTAL","ITEM_ID"])
        
        # Create a copy of the order_namevalues dataframe
        df_status_orders = df_order_namevalues.copy()

        # Rename columns to match the order_namevalues dataframe
        df_status_orders = col.rename_columns(df_status_orders, {
            "ORDER_NUMBER": "ORDERNUMBER"})

        # Add columns from order_namevalues dataframe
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

        # Create ORDER_STATUS_NAME column from ORDERSTATUSID column
        df_complete_orders = col.map_column_from_dict(
            df_complete_orders,
            source_column="ORDERSTATUSID",
            target_column="ORDER_STATUS_NAME",
            mapping=NAME_ORDER_STATUS,
            default_value="UNKNOWN",
        )

        # Create CLIENTSHORTNAME from CLIENTID for API source.
        df_complete_orders = col.add_clientshortname_from_clientid(
            df_complete_orders,
            clientid_column="CLIENTID",
            target_column="CLIENTSHORTNAME",
            mapping=id_shortname_dict,
        )

        if "CHANNEL_NAME" not in df_complete_orders.columns and "CHANNEL" in df_complete_orders.columns:
            df_complete_orders = col.rename_columns(
                df_complete_orders,
                {"CHANNEL": "CHANNEL_NAME"},
            )

        # Convert datetime columns to M/D/Y format to use in the charts
        df_complete_orders = col.convert_api_datetime_columns_to_mdy(
            df_complete_orders,
            [
                "ATNEWDATE",    
                "ORDERDATE",
                "DESPATCHDATE",
                "REQUIREDDESPATCHDATE",
                "PICKINGSTARTTIME",
                "PICKINGFINISHTIME",
            ],
        )

        # Use ORDERDATE as the only start reference for calculations.
        if "ORDERDATE" in df_complete_orders.columns:
            df_complete_orders["START_REFERENCE_DATE"] = pd.to_datetime(
                df_complete_orders["ORDERDATE"],
                errors="coerce",
            )
        else:
            df_complete_orders["START_REFERENCE_DATE"] = pd.NaT

        # PROCESSCOMPLETE = ORDERDATE -> DESPATCHDATE in business days/hours.
        df_complete_orders = col.add_business_duration_days_hours_columns(
            df_complete_orders,
            start_column="START_REFERENCE_DATE",
            end_column="DESPATCHDATE",
            holidays=us_holidays,
            days_column="PROCESSCOMPLETE_DAYS",
            hours_column="PROCESSCOMPLETE_HOURS",
        )

        # If PICKINGFINISHTIME is missing, use DESPATCHDATE as fallback for picking-based calculations.
        picking_finish = (
            pd.to_datetime(df_complete_orders["PICKINGFINISHTIME"], errors="coerce")
            if "PICKINGFINISHTIME" in df_complete_orders.columns
            else pd.Series(pd.NaT, index=df_complete_orders.index)
        )
        despatch_reference = (
            pd.to_datetime(df_complete_orders["DESPATCHDATE"], errors="coerce")
            if "DESPATCHDATE" in df_complete_orders.columns
            else pd.Series(pd.NaT, index=df_complete_orders.index)
        )
        missing_picking_finish_mask = picking_finish.isna() & despatch_reference.notna()
        df_complete_orders["PICKINGFINISHTIME_EFFECTIVE"] = picking_finish.combine_first(despatch_reference)

        # TIMESTARTPICKING = START_REFERENCE_DATE -> PICKINGSTARTTIME in business days/hours.
        df_complete_orders = col.add_business_duration_days_hours_columns(
            df_complete_orders,
            start_column="START_REFERENCE_DATE",
            end_column="PICKINGSTARTTIME",
            holidays=us_holidays,
            days_column="TIMESTARTPICKING_DAYS",
            hours_column="TIMESTARTPICKING_HOURS",
        )

        # TOTALTIMEPICKING = PICKINGSTARTTIME -> PICKINGFINISHTIME in business days/hours.
        df_complete_orders = col.add_business_duration_days_hours_columns(
            df_complete_orders,
            start_column="PICKINGSTARTTIME",
            end_column="PICKINGFINISHTIME_EFFECTIVE",
            holidays=us_holidays,
            days_column="TOTALTIMEPICKING_DAYS",
            hours_column="TOTALTIMEPICKING_HOURS",
        )

        # TIMECREATIONUNTILPACKED = START_REFERENCE_DATE -> PICKINGFINISHTIME in business days/hours.
        df_complete_orders = col.add_business_duration_days_hours_columns(
            df_complete_orders,
            start_column="START_REFERENCE_DATE",
            end_column="PICKINGFINISHTIME_EFFECTIVE",
            holidays=us_holidays,
            days_column="TIMECREATIONUNTILPACKED_DAYS",
            hours_column="TIMECREATIONUNTILPACKED_HOURS",
        )

        # TIMESTAGE = PICKINGFINISHTIME -> DESPATCHDATE in business days/hours.
        df_complete_orders = col.add_business_duration_days_hours_columns(
            df_complete_orders,
            start_column="PICKINGFINISHTIME_EFFECTIVE",
            end_column="DESPATCHDATE",
            holidays=us_holidays,
            days_column="TIMESTAGE_DAYS",
            hours_column="TIMESTAGE_HOURS",
        )

        # CUTOFFTIMECOMPLIANCE:
        # Late only when ORDERDATE is between 11:00 and 18:00 (inclusive)
        # and REQUIREDDESPATCHDATE has the same date as ORDERDATE.
        # Otherwise On Time.
        order_datetime = (
            pd.to_datetime(df_complete_orders["ORDERDATE"], errors="coerce")
            if "ORDERDATE" in df_complete_orders.columns
            else pd.Series(pd.NaT, index=df_complete_orders.index)
        )
        required_despatch_datetime = (
            pd.to_datetime(df_complete_orders["REQUIREDDESPATCHDATE"], errors="coerce")
            if "REQUIREDDESPATCHDATE" in df_complete_orders.columns
            else pd.Series(pd.NaT, index=df_complete_orders.index)
        )
        df_complete_orders["CUTOFFTIMECOMPLIANCE"] = None
        valid_order_datetime = order_datetime.notna()
        valid_datetimes = valid_order_datetime & required_despatch_datetime.notna()
        order_minutes = (
            order_datetime.dt.hour * 60
            + order_datetime.dt.minute
            + (order_datetime.dt.second / 60)
        )
        is_between_11_and_18 = (order_minutes >= (11 * 60)) & (order_minutes <= (18 * 60))
        same_order_required_date = (
            order_datetime.dt.normalize() == required_despatch_datetime.dt.normalize()
        )
        late_mask = valid_datetimes & is_between_11_and_18 & same_order_required_date
        on_time_mask = valid_order_datetime & ~late_mask
        df_complete_orders.loc[late_mask, "CUTOFFTIMECOMPLIANCE"] = "Late"
        df_complete_orders.loc[on_time_mask, "CUTOFFTIMECOMPLIANCE"] = "On Time"

        # ONTIME by client rules.
        df_complete_orders = col.add_ontime_by_client_rules(
            df_complete_orders,
            client_column="CLIENTSHORTNAME",
            target_column="ONTIME",
            rules=ontime_rules_by_client,
        )

        # ONTIME is valid only for DESPATCHED orders.
        if "ORDER_STATUS_NAME" in df_complete_orders.columns:
            despatched_mask = (
                df_complete_orders["ORDER_STATUS_NAME"]
                .astype("string")
                .str.upper()
                .str.strip()
                == "DESPATCHED"
            )
            df_complete_orders.loc[~despatched_mask, "ONTIME"] = None

        # Observation column for rows with missing timestamps used by calculations.
        df_complete_orders = col.add_observation_missing_datetime_columns(
            df_complete_orders,
            required_columns=[
                "START_REFERENCE_DATE",
                "DESPATCHDATE",
                "PICKINGSTARTTIME",
                "PICKINGFINISHTIME_EFFECTIVE",
            ],
            target_column="OBSERVATION",
        )

        # Explicit note when PICKINGFINISHTIME was replaced by DESPATCHDATE.
        if missing_picking_finish_mask.any():
            fallback_note = "PICKINGFINISHTIME missing; DESPATCHDATE used as fallback"
            existing_obs = (
                df_complete_orders["OBSERVATION"]
                .astype("string")
                .fillna("")
                .str.strip()
            )
            df_complete_orders.loc[missing_picking_finish_mask, "OBSERVATION"] = existing_obs[
                missing_picking_finish_mask
            ].apply(
                lambda text: fallback_note if text == "" else f"{text}; {fallback_note}"
            )

        # Align FIRSTNAME/COMPANYNAME for known client naming rules.
        df_complete_orders = col.apply_firstname_companyname_validations(
            df_complete_orders,
            firstname_column="FIRSTNAME",
            companyname_column="COMPANYNAME",
        )

        # Snapshot before month/quarter filters (monthly history chart ignores those).
        df_before_sidebar_time_filters = df_complete_orders.copy()

        # Apply filters to the dataframe (used by KPI sections and charts).
        df_complete_orders = filters.apply_analysis_filters(
            df_complete_orders,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="DESPATCHDATE",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )

        df_outbound_monthly_chart = filters.apply_analysis_filters(
            df_before_sidebar_time_filters,
            month_filter="All",
            client_filter=client_filter,
            period_filter="All",
            date_column="DESPATCHDATE",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )

        df_outbound_volume_trends = filters.apply_analysis_filters(
            df_before_sidebar_time_filters,
            month_filter="All",
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="DESPATCHDATE",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )

        # Calculate orders compliance summary from filtered data.
        orders_compliance_summary = out_analysis.calculate_despatched_ontime_summary(
            df_complete_orders,
            order_column="ORDERNUMBER",
            status_column="ORDER_STATUS_NAME",
            ontime_column="ONTIME",
            quantity_column="ITEM_QUANTITY",
            despatched_value="DESPATCHED",
        )

        # Calculate process metrics from filtered data.
        process_metrics = out_analysis.calculate_outbound_process_time_summary(
            df_complete_orders,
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

        # Set historical reference date column to filters
        historical_reference_date_column = "DESPATCHDATE"

        # Build a friendly date-time view for screen and report downloads.
        df_orders_detail_view = build_orders_detail_export_view(df_complete_orders)

        st.success("Orders data loaded successfully from API")

        #st.subheader("Orders API")
        #st.dataframe(orders_data["orders_detail"], use_container_width=True)# This is the original dataframe from the API

        st.subheader("Orders Detail")
        st.dataframe(df_orders_detail_view, use_container_width=True)# Formatted dataframe for visualization
        st.download_button(
            label="Download Orders Detail (CSV)",
            data=df_orders_detail_view.to_csv(index=False).encode("utf-8-sig"),
            file_name="orders_detail_report.csv",
            mime="text/csv",
            key="download_orders_detail_api",
        )

        #st.subheader("Order NameValues")
        #st.dataframe(orders_data["order_namevalues"], use_container_width=True)

        #st.subheader("Order Item NameValues")
        #st.dataframe(orders_data["order_item_namevalues"], use_container_width=True)

    except Exception as error:
        st.error(f"Error loading Orders data: {error}")


# TRANSFORM EXCEL/CSV ASN DATAFRAMES =====================================
uploaded_file_orders = None
if st.session_state["orders_data_source"] == "Excel/CSV":
    uploaded_file_orders = st.file_uploader(
        "Upload Orders file (Excel or CSV)",
        type=["csv", "xlsx", "xls"],
    )

# ORDERS FILE UPLOAD =================================
required_columns_orders = [
    "ORDER_NUMBER","ORDER_STATUS","AT_NEW_DATE","DESPATCH_DATE","TOTAL_ITEMS","COMPANY_NAME","FIRSTNAME",
    "ADDRESS_1","TOWN","COUNTY","DELIVERY_NOTES","COURIER_SERVICE","CHANNEL","CLIENTSHORTNAME","MINTSOFT_ORDER_ID",
    "REQUIRED_DESPATCH_DATE","TRACKING_NUMBER"
]

if uploaded_file_orders is not None:
    try:
        dataframe = load_tabular_file(uploaded_file_orders, required_columns_orders)

        # Create a copy of the orders_detail dataframe
        df_complete_orders = dataframe.copy()

        # Rename columns same with upload file
        df_complete_orders = col.rename_columns(df_complete_orders, {
            "ORDER_NUMBER": "ORDERNUMBER",
            "ORDER_STATUS": "ORDERSTATUS",
            "ORDER_DATE": "ORDERDATE",
            "AT_NEW_DATE": "ATNEWDATE",
            "DESPATCH_DATE": "DESPATCHDATE",
            "REQUIRED_DESPATCH_DATE": "REQUIREDDESPATCHDATE",
            "CHANNEL": "CHANNEL_NAME",
        })

        # Convert datetime columns to M/D/Y format to use in the charts
        df_complete_orders = col.convert_api_datetime_columns_to_mdy(
            df_complete_orders,
            [
                "ATNEWDATE",
                "ORDERDATE",
                "DESPATCHDATE",
                "REQUIREDDESPATCHDATE",
            ],
        )

        # Use ORDERDATE as the only start reference for calculations.
        if "ORDERDATE" in df_complete_orders.columns:
            df_complete_orders["START_REFERENCE_DATE"] = pd.to_datetime(
                df_complete_orders["ORDERDATE"],
                errors="coerce",
            )
        else:
            df_complete_orders["START_REFERENCE_DATE"] = pd.NaT

        # PROCESSCOMPLETE = ORDERDATE -> DESPATCHDATE in business days/hours.
        df_complete_orders = col.add_business_duration_days_hours_columns(
            df_complete_orders,
            start_column="START_REFERENCE_DATE",
            end_column="DESPATCHDATE",
            holidays=us_holidays,
            days_column="PROCESSCOMPLETE_DAYS",
            hours_column="PROCESSCOMPLETE_HOURS",
        )

        # ONTIME by client rules (file source uses CLIENTSHORTNAME from file).
        df_complete_orders = col.add_ontime_by_client_rules(
            df_complete_orders,
            client_column="CLIENTSHORTNAME",
            target_column="ONTIME",
            rules=ontime_rules_by_client,
        )

        # File upload: ONTIME is valid only for DESPATCHED orders.
        status_column = None
        if "ORDER_STATUS_NAME" in df_complete_orders.columns:
            status_column = "ORDER_STATUS_NAME"
        elif "ORDERSTATUS" in df_complete_orders.columns:
            status_column = "ORDERSTATUS"

        if status_column is not None:
            despatched_mask = (
                df_complete_orders[status_column]
                .astype("string")
                .str.upper()
                .str.strip()
                == "DESPATCHED"
            )
            df_complete_orders.loc[~despatched_mask, "ONTIME"] = None

        # File upload flow: only PROCESSCOMPLETE is required.
        df_complete_orders = col.add_observation_missing_datetime_columns(
            df_complete_orders,
            required_columns=[
                "START_REFERENCE_DATE",
                "DESPATCHDATE",
            ],
            target_column="OBSERVATION",
        )

        # CUTOFFTIMECOMPLIANCE:
        # Late only when ORDERDATE is between 11:00 and 18:00 (inclusive)
        # and REQUIREDDESPATCHDATE has the same date as ORDERDATE.
        # Otherwise On Time.
        order_datetime = (
            pd.to_datetime(df_complete_orders["ORDERDATE"], errors="coerce")
            if "ORDERDATE" in df_complete_orders.columns
            else pd.Series(pd.NaT, index=df_complete_orders.index)
        )
        required_despatch_datetime = (
            pd.to_datetime(df_complete_orders["REQUIREDDESPATCHDATE"], errors="coerce")
            if "REQUIREDDESPATCHDATE" in df_complete_orders.columns
            else pd.Series(pd.NaT, index=df_complete_orders.index)
        )
        df_complete_orders["CUTOFFTIMECOMPLIANCE"] = None
        valid_order_datetime = order_datetime.notna()
        valid_datetimes = valid_order_datetime & required_despatch_datetime.notna()
        order_minutes = (
            order_datetime.dt.hour * 60
            + order_datetime.dt.minute
            + (order_datetime.dt.second / 60)
        )
        is_between_11_and_18 = (order_minutes >= (11 * 60)) & (order_minutes <= (18 * 60))
        same_order_required_date = (
            order_datetime.dt.normalize() == required_despatch_datetime.dt.normalize()
        )
        late_mask = valid_datetimes & is_between_11_and_18 & same_order_required_date
        on_time_mask = valid_order_datetime & ~late_mask
        df_complete_orders.loc[late_mask, "CUTOFFTIMECOMPLIANCE"] = "Late"
        df_complete_orders.loc[on_time_mask, "CUTOFFTIMECOMPLIANCE"] = "On Time"

        # Align FIRSTNAME/COMPANYNAME for known client naming rules.
        df_complete_orders = col.apply_firstname_companyname_validations(
            df_complete_orders,
            firstname_column="FIRSTNAME",
            companyname_column="COMPANYNAME",
        )

        df_before_sidebar_time_filters = df_complete_orders.copy()

        # Apply filters to the dataframe (used by KPI sections and charts).
        df_complete_orders = filters.apply_analysis_filters(
            df_complete_orders,
            month_filter=month_filter,
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="DESPATCHDATE",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )

        df_outbound_monthly_chart = filters.apply_analysis_filters(
            df_before_sidebar_time_filters,
            month_filter="All",
            client_filter=client_filter,
            period_filter="All",
            date_column="DESPATCHDATE",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )

        df_outbound_volume_trends = filters.apply_analysis_filters(
            df_before_sidebar_time_filters,
            month_filter="All",
            client_filter=client_filter,
            period_filter=period_filter,
            date_column="DESPATCHDATE",
            client_column="CLIENTSHORTNAME",
            year_filter=year_filter,
        )

        # Calculate orders compliance summary from filtered data.
        file_status_column = "ORDER_STATUS_NAME" if "ORDER_STATUS_NAME" in df_complete_orders.columns else "ORDERSTATUS"
        orders_compliance_summary = out_analysis.calculate_despatched_ontime_summary(
            df_complete_orders,
            order_column="ORDERNUMBER",
            status_column=file_status_column,
            ontime_column="ONTIME",
            quantity_column="ITEM_QUANTITY",
            despatched_value="DESPATCHED",
        )

        # Calculate process metrics from filtered data.
        process_metrics = out_analysis.calculate_outbound_process_time_summary(
            df_complete_orders,
            status_column=file_status_column,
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

        # Set historical reference date column to filters
        historical_reference_date_column = "DESPATCHDATE"

        # Build a friendly date-time view for screen and report downloads.
        df_orders_detail_view = build_orders_detail_export_view(df_complete_orders)

        st.success("Orders data loaded successfully from Excel/CSV")

        st.subheader("Orders Detail")
        st.dataframe(df_orders_detail_view, use_container_width=True)
        st.download_button(
            label="Download Orders Detail (CSV)",
            data=df_orders_detail_view.to_csv(index=False).encode("utf-8-sig"),
            file_name="orders_detail_report.csv",
            mime="text/csv",
            key="download_orders_detail_file",
        )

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
if df_outbound_monthly_chart is not None and not df_outbound_monthly_chart.empty:
    monthly_despatched_fig = out_analysis.build_monthly_despatched_ontime_bar_chart(
        df_outbound_monthly_chart,
    )
    st.plotly_chart(monthly_despatched_fig, use_container_width=True, key="monthly_despatched_ontime_main")
else:
    st.caption(
        "Load orders from the API or upload a file to see monthly DESPATCHED volume, "
        "On Time % (line), trend line, and detailed hover on each bar."
    )

# DESPATCHED ORDERS BY CHANNEL (PIE) ====================================================================
ui.section_title("DESPATCHED ORDERS BY CHANNEL")
if df_complete_orders is not None and not df_complete_orders.empty:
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
if df_outbound_volume_trends is not None and not df_outbound_volume_trends.empty:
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
if df_complete_orders is not None and not df_complete_orders.empty:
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
if df_complete_orders is not None and not df_complete_orders.empty:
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
