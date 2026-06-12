"""Finances: carga de archivos, Business Line y resumen de ingresos."""

from __future__ import annotations

import calendar

import pandas as pd
import streamlit as st
from sqlalchemy.exc import OperationalError

import utils.ui as ui
from services.finance_analysis_pipeline import (
    FinanceAnalysisPipelineTracker,
    format_pipeline_step_line,
    refresh_quickbooks_derived_with_tracker,
)
from services.finance_analytics_refresh import (
    refresh_all_quickbooks_derived_analytics_from_scratch,
)
from services.finance_analytics_persist import finance_db_operational_hint
from services.finance_business_line import run_finance_analysis
from services.finance_db import (
    finance_table_has_rows,
    load_primus_dataframe,
    sync_primus_snapshot,
    sync_quickbooks_register,
)
from services.finance_multisuser import (
    attach_quickapp_details,
    build_services_summary_from_database,
)
from services.finance_register_db import (
    load_consolidated_register_from_db,
    split_register_by_entity,
)
from services.finance_commercial_charts import build_commercial_ytd_grouped_bar_figure
from services.finance_view_context import (
    build_finance_data_status,
    finance_db_has_view_data,
    get_finance_refresh_token,
    load_last_analysis_period,
    resolve_default_analysis_period,
)
from services.finance_register_income import (
    filter_register_for_period,
    pending_review_for_period,
)
from services.finance_quickbooks_customer_analytics import (
    build_customer_summary_ytd_display,
)
from services.finance_primus_analytics import (
    load_primus_analytics_dataframe,
    primus_analytics_for_display,
    refresh_primus_analytics,
)
from services.finance_quickapp_analytics import (
    load_quickapp_analytics_dataframe,
    quickapp_analytics_for_display,
    refresh_quickapp_analytics_for_period,
)
from services.finance_quickapp_service_classification import (
    load_quickapp_service_classification_dataframe,
    quickapp_service_classification_for_display,
    refresh_quickapp_service_classification_for_period,
)
from services.finance_primus_parser import (
    build_primus_contribution_summary,
    build_primus_validation_detail,
    parse_primus_file,
    summarize_primus_for_income_matrix,
    summarize_primus_ftl_for_income_matrix,
)
from services.finance_register_parser import (
    FINANCE_REGISTER_HEADERS,
    parse_finance_register,
)
from services.finance_business_days import (
    compute_month_business_metrics,
    month_business_metrics_table,
)
from services.finance_budget import (
    BUDGET_COLUMNS,
    build_budget_history_display,
    build_budget_template_csv,
    pending_budget_to_display,
    parse_budget_file,
    upsert_budget_rows,
    validate_budget_df,
)
from services.finance_customer_analysis import enrich_consolidated_with_customers
from services.finance_customer_quickbooks import (
    CUSTOMER_COLUMNS,
    build_customer_template_csv,
    parse_customer_file,
    upsert_customer_rows,
    validate_customer_df,
)
from services.finance_bl_lines import BL_FTL, BL_LTL, BL_WH_QUICK, INCOME_ROWS
from services.finance_compliance_history import (
    build_ytd_executed_analysis_table,
    build_ytd_executed_by_bl,
    build_ytd_pct_execution_by_bl,
    ytd_bl_card_metrics,
    ytd_executed_growth_table_for_display,
)
from services.finance_customer_summary import (
    build_customer_bl_distribution_frame,
    build_customer_summary_pivot_df,
    business_line_filter_options,
    customer_bl_count_card_metrics,
    filter_customer_bl_analytics,
    load_customer_summary_source,
)
from services.finance_newcustomer_gauges import (
    card_ranking_colors,
)
from services.finance_table_totals import (
    append_row_and_column_totals,
    commercial_ytd_summable_columns,
)
from services.finance_ytd_charts import (
    build_ytd_bl_heatmap_figure,
    build_ytd_monthly_total_bar_figure,
)
from services.finance_quickbooks_commercial_ytd import (
    build_commercial_ytd_by_bdm,
    build_commercial_ytd_table_with_growth,
    commercial_bdm_card_metrics,
    commercial_ytd_table_for_display,
)
from services.finance_quickbooks_newcustomer_by_bdm import (
    build_newcustomer_by_bdm_template_csv,
    parse_newcustomer_by_bdm_file,
    upsert_newcustomer_by_bdm_upload_rows,
    validate_newcustomer_by_bdm_upload_df,
)
from services.finance_quotes import (
    available_quote_business_lines,
    bdm_filter_options,
    build_quotes_status_summary,
    build_quotes_top_profit_display,
    compute_quotes_summary_metrics,
    customer_filter_options,
    filter_quotes_consolidated,
    load_quotes_consolidated_long,
    month_filter_options,
    quotes_for_display,
    sync_quotes_for_analysis_period,
    quotes_consolidated_has_period,
    year_filter_options,
)
from services.finance_quotes_parser import (
    DRAYAGE_QUOTES_COLUMNS,
    FTL_QUOTES_COLUMNS,
    build_drayage_quotes_template_csv,
    build_ftl_quotes_template_csv,
    parse_drayage_quotes_file,
    parse_ftl_quotes_file,
)
from services.finance_services_summary import (
    BUDGET_COMPLIANCE_DISPLAY_NAMES,
    COL_COMPLIANCE_FORECAST,
    COL_CUMPLIMIENTO,
    ServicesSummaryResult,
    available_month_options,
    bl_compliance_forecast_totals,
    bl_compliance_summary_for_display,
    budget_compliance_summary_totals,
    build_bi_smart_contribution_summary,
    analysis_fecha_solicitud_through_date,
    format_analysis_fecha_solicitud_through_label,
    matrix_for_display,
    parse_compliance_pct_label,
    run_services_summary,
)
from utils.auth import require_login
from utils.formatters import format_number

st.set_page_config(
    page_title="Financial Analysis | Quick Control Tower",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
ui.apply_global_styles()

# --- Sidebar: analysis month + refresh (DB-first view) ---
st.sidebar.markdown("### Filters")

_month_options_sidebar = available_month_options()
if _month_options_sidebar:
    if "finance_services_month" not in st.session_state:
        st.session_state["finance_services_month"] = resolve_default_analysis_period(
            _month_options_sidebar,
            selected_label=None,
        )
    _analysis_month_labels = [label for _, _, label in _month_options_sidebar]
    if st.session_state.get("finance_services_month") not in _analysis_month_labels:
        st.session_state["finance_services_month"] = resolve_default_analysis_period(
            _month_options_sidebar,
            selected_label=st.session_state.get("finance_services_month"),
        )
    st.sidebar.selectbox(
        "Analysis month",
        _analysis_month_labels,
        key="finance_services_month",
    )
else:
    st.sidebar.warning("No months available in the snapshot. Run the services ETL.")

ui.page_header(
    title="Financial Analysis",
    subtitle="Financial Analysis of All Business Lines (Budget, Revenue, and Costs)",
)

BUDGET_FILE_HELP = (
    "Required columns: "
    + ", ".join(BUDGET_COLUMNS)
    + ". Every row must include BL, BUDGET, MONTH, and YEAR."
)

FINANCE_FILE_HELP = (
    "CSV or Excel (.xlsx, .xls). Standard or alternate headers: "
    "Date (Transaction date), Account (Full name), Split (Item split account), "
    "Memo/Description (Description), plus Transaction Type, Num, Name, Amount, Balance."
)
PRIMUS_FILE_HELP = (
    "Primus export: row 1 discarded, headers on row 2. Requires BillTo Amount, "
    "Current Status, and Mode. Upload saves to PostgreSQL only; "
    "Budget Compliance totals are calculated when you run Analysis. "
    f"Mode = LTL → {BL_LTL}; Mode = FULL TRUCKLOAD → {BL_FTL}."
)
DRAYAGE_QUOTES_FILE_HELP = (
    "Required columns: "
    + ", ".join(DRAYAGE_QUOTES_COLUMNS)
    + "."
)
FTL_QUOTES_FILE_HELP = (
    "Required columns: "
    + ", ".join(FTL_QUOTES_COLUMNS)
    + "."
)
DRAYAGE_QUOTES_TEMPLATE_HELP = (
    "Template with all Drayage Quotes columns. Fill and upload the file."
)
FTL_QUOTES_TEMPLATE_HELP = (
    "Template with all FTL Quotes columns. Fill and upload the file."
)
BUDGET_TEMPLATE_HELP = (
    "Template with BL, BUDGET, MONTH, and YEAR columns. Fill BUDGET and upload the file."
)

_SESSION_BJ = "finance_df_blue_jay"
_SESSION_QL = "finance_df_quick_logistics"
_SESSION_PRIMUS_APROBADO = "finance_primus_aprobado"
_SESSION_PRIMUS_EJECUCION = "finance_primus_en_ejecucion"
_SESSION_PRIMUS_DETAIL = "finance_primus_detail"
_SESSION_PRIMUS_LOADED = "finance_primus_loaded"
_SESSION_DRAYAGE_QUOTES = "finance_df_drayage_quotes"
_SESSION_FTL_QUOTES = "finance_df_ftl_quotes"
_SESSION_ANALYSIS = "finance_analysis_df"
_SESSION_SERVICES_SUMMARY = "finance_services_summary_pivot"
_SESSION_SERVICES_PERIOD = "finance_services_summary_period"
_SESSION_SERVICES_VALIDATION = "finance_services_validation"
_SESSION_BUDGET_PENDING = "finance_budget_pending_df"
_SESSION_BUDGET_SIG = "finance_budget_upload_sig"
_SESSION_CUSTOMER_PENDING = "finance_customer_pending_df"
_SESSION_CUSTOMER_SIG = "finance_customer_upload_sig"
_SESSION_NEWCUSTOMER_PENDING = "finance_newcustomer_pending_df"
_SESSION_NEWCUSTOMER_SIG = "finance_newcustomer_upload_sig"
_SESSION_DB_UPDATE_MESSAGE = "finance_db_update_message"
_SESSION_ANALYSIS_PIPELINE = "finance_analysis_pipeline"
_SESSION_PPTX_BYTES = "finance_pptx_bytes"
_SESSION_PPTX_PERIOD_KEY = "finance_pptx_period_key"

CUSTOMER_FILE_HELP = (
    "Required columns: "
    + ", ".join(CUSTOMER_COLUMNS)
    + ". NAME CUSTOMER must be unique within the file."
)
CUSTOMER_TEMPLATE_HELP = (
    "Template with NAME CUSTOMER and BDM columns. Fill and upload the file."
)
NEWCUSTOMER_FILE_HELP = (
    "Required columns: NAME CUSTOMER, BDM, YEAR, MONTH, AMOUNT. "
    "Each row upserts one new-customer record for the given period."
)
NEWCUSTOMER_TEMPLATE_HELP = (
    "Template with NAME CUSTOMER, BDM, YEAR, MONTH, and AMOUNT columns."
)

_SIG_BJ = "finance_sig_blue_jay"
_SIG_QL = "finance_sig_quick"
_SIG_PRIMUS = "finance_sig_primus"
_SIG_DRAYAGE = "finance_sig_drayage_quotes"
_SIG_FTL = "finance_sig_ftl_quotes"


def _file_signature(uploaded_file) -> str:
    return f"{uploaded_file.name}:{uploaded_file.size}"


def _parse_register_upload(uploaded_file) -> tuple[object, str | None]:
    try:
        with st.spinner(f"Reading {uploaded_file.name}…"):
            result = parse_finance_register(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
        return result, None
    except ValueError as error:
        return None, str(error)
    except Exception as error:
        return None, f"Could not process the file: {error}"


def _primus_loaded_in_session() -> bool:
    return bool(st.session_state.get(_SESSION_PRIMUS_LOADED))


def _parse_primus_upload(uploaded_file) -> str | None:
    """Parsea el export y persiste en ``primus``; transformaciones en Analysis."""
    try:
        with st.spinner(f"Saving {uploaded_file.name} to database…"):
            primus_df = parse_primus_file(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
            st.session_state.pop(_SESSION_PRIMUS_APROBADO, None)
            st.session_state.pop(_SESSION_PRIMUS_EJECUCION, None)
            st.session_state.pop(_SESSION_PRIMUS_DETAIL, None)
            st.session_state["finance_primus_row_count"] = len(primus_df)
            st.session_state.pop("finance_primus_db_error", None)
            try:
                synced = sync_primus_snapshot(primus_df)
                st.session_state["finance_primus_db_inserted"] = synced
                st.session_state[_SESSION_PRIMUS_LOADED] = True
            except Exception as db_error:
                st.session_state.pop(_SESSION_PRIMUS_LOADED, None)
                st.session_state["finance_primus_db_error"] = _finance_db_error_message(
                    db_error
                )
        return None
    except Exception as error:
        st.session_state.pop(_SESSION_PRIMUS_APROBADO, None)
        st.session_state.pop(_SESSION_PRIMUS_EJECUCION, None)
        st.session_state.pop(_SESSION_PRIMUS_DETAIL, None)
        st.session_state.pop(_SESSION_PRIMUS_LOADED, None)
        st.session_state.pop("finance_primus_row_count", None)
        st.session_state.pop("finance_primus_db_inserted", None)
        return str(error)


def _parse_drayage_quotes_upload(uploaded_file) -> str | None:
    try:
        with st.spinner(f"Processing {uploaded_file.name}…"):
            result = parse_drayage_quotes_file(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
            st.session_state[_SESSION_DRAYAGE_QUOTES] = result.dataframe
        return None
    except Exception as error:
        st.session_state.pop(_SESSION_DRAYAGE_QUOTES, None)
        return str(error)


def _parse_ftl_quotes_upload(uploaded_file) -> str | None:
    try:
        with st.spinner(f"Processing {uploaded_file.name}…"):
            result = parse_ftl_quotes_file(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
            st.session_state[_SESSION_FTL_QUOTES] = result.dataframe
        return None
    except Exception as error:
        st.session_state.pop(_SESSION_FTL_QUOTES, None)
        return str(error)


def _clear_downstream_from_primus() -> None:
    for key in (
        _SESSION_DRAYAGE_QUOTES,
        _SESSION_FTL_QUOTES,
        _SIG_DRAYAGE,
        _SIG_FTL,
    ):
        st.session_state.pop(key, None)
    _clear_analysis_outputs()


def _clear_downstream_from_drayage() -> None:
    for key in (
        _SESSION_FTL_QUOTES,
        _SIG_FTL,
    ):
        st.session_state.pop(key, None)
    _clear_analysis_outputs()


def _clear_analysis_outputs() -> None:
    for key in (
        _SESSION_ANALYSIS,
        _SESSION_SERVICES_SUMMARY,
        _SESSION_SERVICES_PERIOD,
        _SESSION_SERVICES_VALIDATION,
    ):
        st.session_state.pop(key, None)


def _clear_downstream_from_blue_jay() -> None:
    for key in (
        _SESSION_QL,
        _SESSION_PRIMUS_APROBADO,
        _SESSION_PRIMUS_EJECUCION,
        _SESSION_PRIMUS_DETAIL,
        _SESSION_PRIMUS_LOADED,
        _SESSION_DRAYAGE_QUOTES,
        _SESSION_FTL_QUOTES,
        _SIG_QL,
        _SIG_PRIMUS,
        _SIG_DRAYAGE,
        _SIG_FTL,
        "finance_primus_db_inserted",
    ):
        st.session_state.pop(key, None)
    _clear_analysis_outputs()


def _clear_downstream_from_quick() -> None:
    for key in (
        _SESSION_PRIMUS_APROBADO,
        _SESSION_PRIMUS_EJECUCION,
        _SESSION_PRIMUS_DETAIL,
        _SESSION_PRIMUS_LOADED,
        _SESSION_DRAYAGE_QUOTES,
        _SESSION_FTL_QUOTES,
        _SIG_PRIMUS,
        _SIG_DRAYAGE,
        _SIG_FTL,
        "finance_primus_db_inserted",
    ):
        st.session_state.pop(key, None)
    _clear_analysis_outputs()


def _format_register_df(df: pd.DataFrame) -> pd.DataFrame:
    display = df.copy()
    if "Date" in display.columns:
        display["Date"] = pd.to_datetime(display["Date"], errors="coerce").dt.strftime(
            "%Y-%m-%d"
        )
    return display


_COMPLIANCE_DISPLAY_COL = BUDGET_COMPLIANCE_DISPLAY_NAMES[COL_CUMPLIMIENTO]
_COMPLIANCE_FORECAST_DISPLAY_COL = BUDGET_COMPLIANCE_DISPLAY_NAMES[
    COL_COMPLIANCE_FORECAST
]


def _finance_db_error_message(error: Exception) -> str:
    if isinstance(error, OperationalError):
        return finance_db_operational_hint(error)
    return str(error)


def _render_analysis_pipeline_panel() -> None:
    """Muestra el checklist del último Analysis (tablas actualizadas)."""
    payload = st.session_state.get(_SESSION_ANALYSIS_PIPELINE)
    if not payload:
        return

    steps = FinanceAnalysisPipelineTracker.from_session_payload(payload)
    if not steps:
        return

    batch_id = payload.get("batch_id", "")
    period_label = payload.get("period_label", "")
    started_at = payload.get("started_at", "")
    finished_at = payload.get("finished_at", "")

    with st.expander("Analysis pipeline — table updates", expanded=True):
        meta_parts = []
        if period_label:
            meta_parts.append(f"Period: **{period_label}**")
        if batch_id:
            meta_parts.append(f"Batch: `{batch_id}`")
        if started_at:
            meta_parts.append(f"Started: {started_at}")
        if finished_at:
            meta_parts.append(f"Finished: {finished_at}")
        if meta_parts:
            st.caption(" · ".join(meta_parts))
        st.caption(
            "Each database table step is also logged in ``etl_sync_run`` "
            f"(pipeline prefix ``finance_analysis_*``, batch ``{batch_id}``)."
        )
        for step in steps:
            st.markdown(format_pipeline_step_line(step))


def _load_budget_compliance_from_db(
    *,
    year_sel: int,
    month_sel: int,
) -> ServicesSummaryResult | None:
    try:
        return build_services_summary_from_database(
            year=year_sel,
            month=month_sel,
        )
    except OperationalError as error:
        st.warning(f"Could not load Budget Compliance from database: {_finance_db_error_message(error)}")
        return None
    except Exception as error:
        st.warning(f"Could not load Budget Compliance from database: {error}")
        return None


def _build_finance_pptx(
    year: int,
    month: int,
    *,
    summary=None,
    progress=None,
) -> bytes:
    from services.finance_pptx_report import build_finance_pptx_report

    return build_finance_pptx_report(
        year,
        month,
        summary=summary,
        progress=progress,
    )


@st.cache_data(show_spinner=False)
def _cached_finance_data_status(refresh_token: str) -> str:
    del refresh_token
    try:
        return build_finance_data_status()
    except Exception:
        return "Data from PostgreSQL · status unavailable"


def _pptx_report_available() -> tuple[bool, str | None]:
    try:
        import pptx  # noqa: F401
    except ImportError:
        return (
            False,
            "Missing python-pptx in this Python environment. "
            "Run: .\\venv\\Scripts\\pip install -r requirements.txt "
            "(or restart Streamlit after installing).",
        )
    return True, None


def _finance_pptx_period_key(year: int, month: int, refresh_token: str) -> str:
    return f"{year}-{month:02d}-{refresh_token}"


def _clear_finance_pptx_session() -> None:
    st.session_state.pop(_SESSION_PPTX_BYTES, None)
    st.session_state.pop(_SESSION_PPTX_PERIOD_KEY, None)


def _render_finance_pptx_sidebar(
    *,
    year_sel: int,
    month_sel: int,
    refresh_token: str,
    display_validation: ServicesSummaryResult | None = None,
) -> None:
    """Genera el PowerPoint solo bajo demanda (no bloquea la carga de indicadores)."""
    pptx_ok, pptx_missing_hint = _pptx_report_available()
    if not pptx_ok and pptx_missing_hint:
        st.sidebar.warning(pptx_missing_hint)

    period_key = _finance_pptx_period_key(year_sel, month_sel, refresh_token)
    if st.session_state.get(_SESSION_PPTX_PERIOD_KEY) != period_key:
        _clear_finance_pptx_session()

    if st.sidebar.button(
        "Generate PowerPoint report",
        key="finance_generate_pptx_report",
        help="Exports KPI cards and chart images (YTD, heatmap, Commercial). Does not run on page load.",
    ):
        status = st.sidebar.status("Building PowerPoint report…", expanded=True)

        def _progress(message: str) -> None:
            status.update(label=message)

        try:
            st.session_state[_SESSION_PPTX_BYTES] = _build_finance_pptx(
                year_sel,
                month_sel,
                summary=display_validation,
                progress=_progress,
            )
            st.session_state[_SESSION_PPTX_PERIOD_KEY] = period_key
            status.update(label="PowerPoint report ready.", state="complete")
        except Exception as error:
            _clear_finance_pptx_session()
            status.update(label=f"PowerPoint report failed: {error}", state="error")

    pptx_bytes = st.session_state.get(_SESSION_PPTX_BYTES)
    if pptx_bytes and st.session_state.get(_SESSION_PPTX_PERIOD_KEY) == period_key:
        st.sidebar.download_button(
            "Download PowerPoint report",
            data=pptx_bytes,
            file_name=f"finance_report_{year_sel}_{month_sel:02d}.pptx",
            mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            key="finance_download_pptx_report",
        )


@st.cache_data(show_spinner="Loading finance data from PostgreSQL…")
def _cached_finance_refresh_token() -> str:
    return get_finance_refresh_token()


@st.cache_data(show_spinner="Loading finance data from PostgreSQL…")
def _cached_budget_compliance(
    year: int,
    month: int,
    refresh_token: str,
) -> ServicesSummaryResult | None:
    del refresh_token
    result = _load_budget_compliance_from_db(year_sel=year, month_sel=month)
    if result is not None:
        result = attach_quickapp_details(result, year=year, month=month)
    return result


def _render_finance_data_banner(refresh_token: str) -> None:
    caption = _cached_finance_data_status(refresh_token)
    st.caption(caption)


def _consolidated_from_session_or_db() -> pd.DataFrame:
    """Registro consolidado desde archivos en sesión o PostgreSQL."""
    if _SESSION_BJ in st.session_state and _SESSION_QL in st.session_state:
        return run_finance_analysis(
            st.session_state[_SESSION_BJ],
            st.session_state[_SESSION_QL],
        )
    db_register = load_consolidated_register_from_db()
    if db_register.empty:
        return db_register
    blue_jay, quick_logistics = split_register_by_entity(db_register)
    if blue_jay.empty and quick_logistics.empty:
        return db_register
    return run_finance_analysis(blue_jay, quick_logistics)


def _analysis_inputs_ready() -> bool:
    if _session_files_ready():
        return True
    try:
        return (
            finance_table_has_rows("quickbooks")
            and finance_table_has_rows("primus")
        )
    except Exception:
        return False


def _render_database_snapshot_status() -> None:
    """Solo avisos operativos; no mostrar metadatos de conexión ni sync en pantalla."""
    primus_error = st.session_state.get("finance_primus_db_error")
    if primus_error:
        st.warning(f"Primus file parsed but could not save to database: {primus_error}")


def _compliance_pct_cell_class(value: object) -> str:
    pct = parse_compliance_pct_label(str(value))
    if pct is None:
        return ""
    if pct < 90:
        return "qct-fin-neg"
    if pct < 98:
        return "qct-fin-neutral"
    return "qct-fin-pos"


def _render_budget_compliance_summary_cards(
    pivot,
    *,
    work_days: int,
    cutoff_days: int,
) -> None:
    totals = budget_compliance_summary_totals(pivot)
    forecast = bl_compliance_forecast_totals(
        pivot,
        work_days=work_days,
        cutoff_days=cutoff_days,
    )
    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    with c1:
        ui.dispatch_total_card(
            "TOTAL BUDGET",
            format_number(totals["total_budget"], decimals=0),
        )
    with c2:
        ui.dispatch_total_card(
            "TOTAL INVOICED",
            format_number(totals["total_invoiced"], decimals=0),
        )
    with c3:
        ui.dispatch_total_card(
            "TOTAL IN PROGRESS",
            format_number(totals["total_in_progress"], decimals=0),
        )
    with c4:
        ui.dispatch_total_card(
            "TOTAL EXECUTED",
            format_number(totals["total_executed"], decimals=0),
        )
    with c5:
        ui.dispatch_total_card(
            "COMPL. %",
            f"{format_number(totals['compliance'] * 100, decimals=2)}%",
        )
    with c6:
        ui.dispatch_total_card(
            "CLOSING FORECAST",
            format_number(forecast["closing_forecast"], decimals=0),
        )
    with c7:
        ui.dispatch_total_card(
            "% COMPL. FORECAST",
            f"{format_number(forecast['compliance_forecast_pct'], decimals=2)}%",
        )


def _render_bl_compliance_summary_table(
    pivot,
    *,
    work_days: int,
    cutoff_days: int,
) -> None:
    bl_summary = bl_compliance_summary_for_display(
        pivot,
        work_days=work_days,
        cutoff_days=cutoff_days,
    )
    if bl_summary.empty:
        st.info("No business-line summary for this period.")
        return
    ui.render_finance_dataframe(
        bl_summary,
        label_column="BL",
        use_container_width=False,
        column_cell_class={
            _COMPLIANCE_FORECAST_DISPLAY_COL: _compliance_pct_cell_class,
            _COMPLIANCE_DISPLAY_COL: _compliance_pct_cell_class,
        },
    )


def _finance_avg_growth_label(pct: object) -> str:
    if pct is None or (isinstance(pct, float) and pd.isna(pct)):
        return "Avg. growth: —"
    return f"Avg. growth: {float(pct):+.1f}%"


def _render_ytd_executed_section(
    *,
    year_sel: int,
    month_sel: int,
    pivot: pd.DataFrame | None = None,
    work_days: int = 0,
    cutoff_days: int = 0,
) -> None:
    st.markdown("##### Monthly Accumulated (YTD)")
    with st.spinner("Loading monthly totals from QuickBooks analytics…"):
        ytd = build_ytd_executed_by_bl(year_sel, month_sel)

    if ytd.empty:
        st.info(
            "No QuickBooks analytics for this year. Load Quick Books files, run **Analysis**, "
            "or refresh ``quickbooks_analytics`` from the register."
        )
        return

    ytd_pct = build_ytd_pct_execution_by_bl(year_sel, month_sel)

    forecast_totals = (
        bl_compliance_forecast_totals(
            pivot,
            work_days=work_days,
            cutoff_days=cutoff_days,
        )
        if pivot is not None and not pivot.empty
        else None
    )
    try:
        total_fig = build_ytd_monthly_total_bar_figure(
            ytd,
            year=year_sel,
            analysis_month=month_sel,
            analysis_closing_forecast=(
                forecast_totals["closing_forecast"] if forecast_totals else None
            ),
            analysis_compliance_forecast_pct=(
                forecast_totals["compliance_forecast_pct"] if forecast_totals else None
            ),
        )
    except OperationalError as error:
        st.warning(
            "Could not load budget data for YTD compliance overlay: "
            f"{_finance_db_error_message(error)}"
        )
        total_fig = build_ytd_monthly_total_bar_figure(
            ytd,
            year=None,
            analysis_month=month_sel,
        )
    st.plotly_chart(total_fig, use_container_width=True, key="finance_ytd_monthly_total")

    bl_metrics = ytd_bl_card_metrics(ytd, through_month=month_sel)
    if not bl_metrics.empty:
        bl_names = list(bl_metrics.index)
        bl_colors = card_ranking_colors(bl_metrics["participation_pct"])
        bl_cols = st.columns(len(bl_names))
        for idx, bl in enumerate(bl_names):
            row = bl_metrics.loc[bl]
            with bl_cols[idx]:
                ui.finance_accent_metric_card(
                    title=str(bl),
                    value=format_number(float(row["accum_through_prev"]), decimals=0),
                    accent_color=bl_colors[str(bl)],
                    lines=[_finance_avg_growth_label(row["avg_growth_pct"])],
                )

    heat_fig = build_ytd_bl_heatmap_figure(
        ytd,
        ytd_pct=ytd_pct,
        title="Invoiced by business line",
    )
    st.plotly_chart(heat_fig, use_container_width=True, key="finance_ytd_bl_heatmap")

    analysis_table = build_ytd_executed_analysis_table(ytd)
    analysis_display = ytd_executed_growth_table_for_display(analysis_table)
    growth_columns = {
        col: ui.finance_growth_cell_class
        for col in analysis_display.columns
        if col.endswith("Δ%") or col == "Avg Growth %"
    }
    ui.render_finance_dataframe(
        analysis_display,
        label_column="BL",
        column_cell_class=growth_columns,
    )


@st.fragment
def _show_budget_compliance_section(
    *,
    year_sel: int,
    month_sel: int,
    validation: ServicesSummaryResult,
) -> None:
    ui.section_title("BUDGET COMPLIANCE")

    pivot = validation.matrix
    if pivot is None or pivot.empty:
        st.info("No Budget Compliance data for this period.")
        return
    metrics = compute_month_business_metrics(year_sel, month_sel)
    _render_budget_compliance_summary_cards(
        pivot,
        work_days=metrics.work_days,
        cutoff_days=metrics.cutoff_days,
    )
    metrics_df = month_business_metrics_table(metrics)
    ui.render_finance_dataframe(
        metrics_df,
        label_column="",
        use_container_width=False,
        compact=True,
    )

    _render_bl_compliance_summary_table(
        pivot,
        work_days=metrics.work_days,
        cutoff_days=metrics.cutoff_days,
    )

    with st.expander("Show budget compliance detail", expanded=False):
        display = matrix_for_display(pivot)
        ui.render_finance_dataframe(
            display,
            label_column="BL",
            download_label="Download Budget Compliance (CSV)",
            download_file_name=f"budget_compliance_{year_sel}_{month_sel:02d}.csv",
            download_key="finance_download_services_summary",
        )

    with st.expander("Show Pending Review transactions", expanded=False):
        consolidated = validation.consolidated_register
        pending_df = pending_review_for_period(
            consolidated if consolidated is not None else pd.DataFrame(),
            year=year_sel,
            month=month_sel,
        )
        if pending_df.empty:
            st.info("No Pending Review transactions for this analysis month.")
        else:
            ui.render_exportable_dataframe(pending_df)

    _render_ytd_executed_section(
        year_sel=year_sel,
        month_sel=month_sel,
        pivot=pivot,
        work_days=metrics.work_days,
        cutoff_days=metrics.cutoff_days,
    )


def _render_customers_summary_section(
    *,
    year_sel: int,
    month_sel: int,
) -> None:
    ui.section_title("CUSTOMERS SUMMARY")

    try:
        source_df = load_customer_summary_source()
    except Exception as error:
        st.error(f"Could not load customer BL analytics: {error}")
        return

    if source_df.empty:
        st.info(
            "No customer BL analytics yet. Run **Analysis** to refresh "
            "``quickbooks_customer_bl_analytics``."
        )
        return

    filter_years = sorted({int(v) for v in source_df["year"].dropna().unique()}, reverse=True)
    year_options = ["All"] + [str(y) for y in filter_years]
    if "finance_customer_summary_filter_year" not in st.session_state:
        st.session_state["finance_customer_summary_filter_year"] = (
            str(year_sel) if year_sel in filter_years else "All"
        )
    if "finance_customer_summary_filter_month" not in st.session_state:
        st.session_state["finance_customer_summary_filter_month"] = "All"

    f1, f2, f3, f4, f5 = st.columns(5)
    with f1:
        year_filter = st.selectbox(
            "Year",
            year_options,
            key="finance_customer_summary_filter_year",
        )
    month_options_list = ["All"] + [calendar.month_name[m] for m in range(1, 13)]
    with f2:
        month_filter = st.selectbox(
            "Month",
            month_options_list,
            key="finance_customer_summary_filter_month",
        )
    with f3:
        bdm_options = ["All"] + sorted(
            {str(v).strip() for v in source_df["bdm"].dropna().unique() if str(v).strip()}
        )
        bdm_filter = st.selectbox(
            "BDM",
            bdm_options,
            key="finance_customer_summary_filter_bdm",
        )
    with f4:
        customer_options = ["All"] + sorted(
            {
                str(v).strip()
                for v in source_df["name_customer"].dropna().unique()
                if str(v).strip()
            }
        )
        customer_filter = st.selectbox(
            "Customer",
            customer_options,
            key="finance_customer_summary_filter_customer",
        )
    with f5:
        bl_options = business_line_filter_options(source_df)
        bl_filter = st.selectbox(
            "Business Line",
            bl_options,
            key="finance_customer_summary_filter_bl",
        )

    year_value = None if year_filter == "All" else int(year_filter)
    month_value = None
    if month_filter != "All":
        month_value = list(calendar.month_name).index(month_filter)

    filtered_for_cards = filter_customer_bl_analytics(
        source_df,
        year=year_value,
        month=month_value,
        bdm=bdm_filter,
        customer=customer_filter,
        business_line=bl_filter,
    )
    filtered_for_table = filter_customer_bl_analytics(
        source_df,
        year=year_value,
        month=None,
        bdm=bdm_filter,
        customer=customer_filter,
        business_line=bl_filter,
    )
    if filtered_for_cards.empty and filtered_for_table.empty:
        st.info("No customers match the selected filters.")
        return

    distribution_df = build_customer_bl_distribution_frame(filtered_for_cards)
    card_metrics = customer_bl_count_card_metrics(distribution_df)
    if not card_metrics.empty:
        card_titles = list(card_metrics.index)
        card_colors = card_ranking_colors(card_metrics)
        card_cols = st.columns(len(card_titles))
        for idx, title in enumerate(card_titles):
            with card_cols[idx]:
                ui.finance_accent_metric_card(
                    title=str(title),
                    value=str(int(card_metrics.loc[title])),
                    accent_color=card_colors[str(title)],
                    lines=[],
                )

    st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)

    summary_table = build_customer_summary_pivot_df(filtered_for_table)
    if summary_table.empty:
        st.info("No customer summary amounts for the selected filters.")
        return

    with st.expander("Show customers summary detail", expanded=False):
        ui.render_exportable_dataframe(summary_table)


@st.fragment
def _render_commercial_performance_ytd_section(
    *,
    year_sel: int,
    month_sel: int,
) -> None:
    ui.section_title("COMMERCIAL PERFORMANCE YTD")

    with st.spinner("Loading commercial YTD from QuickBooks…"):
        ytd = build_commercial_ytd_by_bdm(year_sel, month_sel)

    if ytd.empty:
        st.info(
            "No commercial analytics for this year. Run **Analysis** or use "
            "**Refresh analytics from quickbooks** in UPDATES."
        )
    else:
        card_metrics = commercial_bdm_card_metrics(ytd, through_month=month_sel)
        bdms = list(card_metrics.index)
        bdm_colors = card_ranking_colors(card_metrics["participation_pct"])

        card_cols = st.columns(max(len(bdms), 1))
        for idx, bdm in enumerate(bdms):
            row = card_metrics.loc[bdm]
            with card_cols[idx]:
                ui.finance_accent_metric_card(
                    title=str(bdm),
                    value=format_number(float(row["ytd_total"]), decimals=0),
                    accent_color=bdm_colors[str(bdm)],
                    lines=[
                        f"Avg. monthly: {format_number(float(row['avg_monthly']), decimals=0)}",
                        _finance_avg_growth_label(row["avg_growth_pct"]),
                    ],
                )

        fig = build_commercial_ytd_grouped_bar_figure(
            ytd,
            year=year_sel,
            through_month=month_sel,
            for_print=False,
        )
        if fig is not None:
            st.plotly_chart(
                fig,
                use_container_width=True,
                key="finance_commercial_ytd_grouped_bar",
            )

        growth_table = build_commercial_ytd_table_with_growth(ytd)
        growth_with_totals = append_row_and_column_totals(
            growth_table,
            label_column="BDM",
            sum_columns=commercial_ytd_summable_columns(
                list(growth_table.columns),
                label_column="BDM",
            ),
        )
        growth_display = commercial_ytd_table_for_display(growth_with_totals)
        pct_columns = [
            c
            for c in growth_display.columns
            if c.endswith("Δ%") or c == "Avg Growth %"
        ]
        ui.render_finance_dataframe(
            growth_display,
            label_column="BDM",
            column_cell_class={
                col: ui.finance_growth_cell_class for col in pct_columns
            },
        )



def _render_quotes_section(*, year_sel: int, month_sel: int) -> None:
    ui.section_title("QUOTES")
    try:
        quotes_df = load_quotes_consolidated_long()
    except Exception as error:
        st.error(f"Could not load quotes data: {error}")
        return

    if quotes_df.empty:
        st.info(
            "No quotes in the database yet. Upload Drayage and FTL quote files "
            "and run **Analysis**."
        )
        return

    bl_options = ["All"] + available_quote_business_lines(quotes_df)
    year_options = year_filter_options(quotes_df)
    month_options = month_filter_options()

    default_year = str(year_sel) if str(year_sel) in year_options else year_options[0]
    default_month = calendar.month_name[month_sel]

    f1, f2, f3, f4, f5 = st.columns(5)
    with f1:
        bl_filter = st.selectbox(
            "Business Line",
            bl_options,
            key="finance_quotes_filter_bl",
        )
    with f2:
        year_filter = st.selectbox(
            "Year",
            year_options,
            index=year_options.index(default_year)
            if default_year in year_options
            else 0,
            key="finance_quotes_filter_year",
        )
    with f3:
        month_filter = st.selectbox(
            "Month",
            month_options,
            index=month_options.index(default_month)
            if default_month in month_options
            else 0,
            key="finance_quotes_filter_month",
        )
    with f4:
        customer_filter = st.selectbox(
            "Customer",
            customer_filter_options(quotes_df),
            key="finance_quotes_filter_customer",
        )
    with f5:
        bdm_filter = st.selectbox(
            "BDM",
            bdm_filter_options(quotes_df),
            key="finance_quotes_filter_bdm",
        )

    year_value = None if year_filter == "All" else int(year_filter)
    month_value = None
    if month_filter != "All":
        month_value = list(calendar.month_name).index(month_filter)

    filtered = filter_quotes_consolidated(
        quotes_df,
        business_line=bl_filter,
        year=year_value,
        month=month_value,
        customer=customer_filter,
        bdm=bdm_filter,
    )
    if filtered.empty:
        st.info("No quotes match the selected filters.")
        return

    metrics = compute_quotes_summary_metrics(filtered)
    quote_card_specs: tuple[tuple[str, str, str | None], ...] = (
        ("QUOTES", str(metrics.quote_count), None),
        ("TOTAL QUOTED", format_number(metrics.total_rate, decimals=0), None),
        ("TOTAL COST", format_number(metrics.total_cost, decimals=0), None),
        ("TOTAL PROFIT", format_number(metrics.total_profit, decimals=0), None),
        ("% SUCCESS RATE", f"{metrics.success_rate_pct:.1f}%", None),
        ("WON", str(metrics.won_count), "#4ade80"),
        ("PENDING", str(metrics.pending_count), "#FDD402"),
        ("LOST", str(metrics.lost_count), "#ff5c5c"),
    )
    card_cols = st.columns(len(quote_card_specs))
    for col, (title, value, accent) in zip(card_cols, quote_card_specs, strict=True):
        with col:
            if accent:
                ui.finance_accent_metric_card(
                    title=title,
                    value=value,
                    accent_color=accent,
                    lines=[],
                    uniform=True,
                )
            else:
                ui.dispatch_total_card(title, value, uniform=True)

    summary_rows = build_quotes_status_summary(filtered)
    ui.render_quotes_status_summary_table(summary_rows)

    st.markdown("<div style='margin-top: 1.25rem;'></div>", unsafe_allow_html=True)

    top_profit = build_quotes_top_profit_display(
        quotes_df,
        year=year_sel,
        month=month_sel,
        business_line=bl_filter,
        customer=customer_filter,
        bdm=bdm_filter,
    )
    with st.expander("Top 10 Pending Quotes", expanded=False):
        if top_profit.empty:
            st.info(
                f"No Pending quotes for the analysis month "
                f"({calendar.month_name[month_sel]} {year_sel})."
            )
        else:
            ui.render_finance_dataframe(
                top_profit,
                label_column="Business Line",
                compact=True,
            )


def _filtered_quotes_for_detail() -> pd.DataFrame:
    """Cotizaciones filtradas según los selectores de la sección QUOTES."""
    try:
        quotes_df = load_quotes_consolidated_long()
    except Exception:
        return pd.DataFrame()
    if quotes_df.empty:
        return pd.DataFrame()

    bl_filter = st.session_state.get("finance_quotes_filter_bl", "All")
    year_filter = st.session_state.get("finance_quotes_filter_year", "All")
    month_filter = st.session_state.get("finance_quotes_filter_month", "All")
    customer_filter = st.session_state.get("finance_quotes_filter_customer", "All")
    bdm_filter = st.session_state.get("finance_quotes_filter_bdm", "All")

    year_value = None if year_filter == "All" else int(year_filter)
    month_value = None
    if month_filter != "All":
        month_value = list(calendar.month_name).index(month_filter)

    return filter_quotes_consolidated(
        quotes_df,
        business_line=bl_filter,
        year=year_value,
        month=month_value,
        customer=customer_filter,
        bdm=bdm_filter,
    )


def _render_file_quick_book_content(validation: ServicesSummaryResult) -> None:
    consolidated = validation.consolidated_register
    primus_detail = validation.primus_detail

    st.markdown("##### Quick Books")
    st.caption(
        "Consolidated Blue Jay + Quick Logistics register with **Entity** and **Business Line**."
    )
    if consolidated is None or consolidated.empty:
        st.info("No consolidated register available.")
    else:
        ui.render_exportable_dataframe(_format_register_df(consolidated))

    st.markdown("##### Primus")
    st.caption(
        f"LTL (Mode = LTL → **{BL_LTL}**) and FULL TRUCKLOAD (→ **{BL_FTL}**) rows, "
        "with **Columna resumen** assigned on Analysis."
    )
    if primus_detail is None or primus_detail.empty:
        st.info("No Primus detail available.")
    else:
        ui.render_exportable_dataframe(primus_detail)


def _render_financial_history_content() -> None:
    with st.expander("HISTORY BUDGET", expanded=False):
        _render_history_budget_table()


def _show_files_detail_section(
    validation: ServicesSummaryResult,
    *,
    period_label: str,
    year_sel: int,
    month_sel: int,
) -> None:
    ui.section_title("FILES")
    with st.expander("DETAIL TABLES", expanded=False):
        with st.expander("Show summary totals", expanded=False):
            st.markdown("##### Quick Books")
            st.caption("Register totals → **FACTURADO** column in Budget Compliance.")
            reg_detail = validation.register_facturado_detail
            if reg_detail is None or reg_detail.empty:
                st.info("No Quick Books totals available.")
            else:
                ui.render_exportable_dataframe(reg_detail)

            st.markdown("##### QuickApp")
            st.caption(f"Database snapshot — **{period_label}**.")
            bi_summary = build_bi_smart_contribution_summary(validation.bi_smart_used_in_matrix)
            if bi_summary.empty:
                st.info("No QuickApp totals for this month.")
            else:
                ui.render_exportable_dataframe(bi_summary)

            st.markdown("##### Primus")
            st.caption(
                f"Totals → **{BL_LTL}** (Mode = LTL) and **{BL_FTL}** (Mode = FULL TRUCKLOAD). "
                "Columna resumen: APROBADO NO FACTURADO / EN EJECUCIÓN."
            )
            primus_detail = validation.primus_detail
            if primus_detail is None or primus_detail.empty:
                st.info("No Primus totals available.")
            else:
                primus_summary = build_primus_contribution_summary(primus_detail)
                ui.render_exportable_dataframe(primus_summary)

            if validation.quickapp_fecha_solicitud_through is not None:
                quickapp_through = validation.quickapp_fecha_solicitud_through.strftime(
                    "%Y-%m-%d"
                )
            elif (
                validation.quickapp_service_classification is not None
                and not validation.quickapp_service_classification.empty
                and "fecha_solicitud" in validation.quickapp_service_classification.columns
            ):
                max_fecha = pd.to_datetime(
                    validation.quickapp_service_classification["fecha_solicitud"],
                    errors="coerce",
                ).max()
                quickapp_through = (
                    max_fecha.strftime("%Y-%m-%d")
                    if pd.notna(max_fecha)
                    else format_analysis_fecha_solicitud_through_label()
                )
            else:
                quickapp_through = format_analysis_fecha_solicitud_through_label()
            st.markdown("##### QuickApp Analytics")
            st.caption(
                f"Analysis period **{period_label}** — Fecha de solicitud through "
                f"**{quickapp_through}** (day before Analysis). Aggregated rows included "
                "in Budget Compliance (same classification rules as the matrix)."
            )
            quickapp_analytics = validation.quickapp_analytics
            if quickapp_analytics is None or quickapp_analytics.empty:
                st.info(
                    "No QuickApp analytics for this analysis period. "
                    "Run the BI Smart ETL or **Analysis** to refresh."
                )
            else:
                quickapp_display = quickapp_analytics_for_display(quickapp_analytics)
                ui.render_exportable_dataframe(quickapp_display)

            st.markdown("##### QuickApp Service Classification")
            st.caption(
                f"Analysis period **{period_label}** — Fecha de solicitud through "
                f"**{quickapp_through}**. One row per service ID with Budget Compliance "
                "BL/column assignment."
            )
            service_classification = validation.quickapp_service_classification
            if service_classification is None or service_classification.empty:
                st.info(
                    "No QuickApp service classification for this period. "
                    "Run the BI Smart ETL or **Analysis** to refresh."
                )
            else:
                classification_display = quickapp_service_classification_for_display(
                    service_classification
                )
                ui.render_exportable_dataframe(classification_display)

            st.markdown("##### Primus Analytics")
            st.caption(
                "Database snapshot — aggregated by Mode, Current Status, and Columna resumen."
            )
            primus_analytics = validation.primus_analytics
            if primus_analytics is None or primus_analytics.empty:
                st.info("No Primus analytics available.")
            else:
                analytics_display = primus_analytics_for_display(primus_analytics)
                ui.render_exportable_dataframe(analytics_display)

        with st.expander("Show customer summary", expanded=False):
            missing = validation.customer_missing or []
            if missing:
                st.warning(
                    f"{len(missing):,} Name Customer value(s) not found in customer_quickbooks:"
                )
                ui.render_exportable_dataframe(pd.DataFrame({"Name Customer": missing}))

            summary = build_customer_summary_ytd_display(
                year=year_sel,
                through_month=month_sel,
            )
            if summary.empty:
                st.info("No customer summary for the selected analysis month.")
            else:
                ui.render_exportable_dataframe(summary)

        with st.expander("Show quotes detail", expanded=False):
            filtered_quotes = _filtered_quotes_for_detail()
            if filtered_quotes.empty:
                st.info("No quotes match the selected filters.")
            else:
                ui.render_exportable_dataframe(quotes_for_display(filtered_quotes))

        with st.expander("FILE QUICK BOOK", expanded=False):
            _render_file_quick_book_content(validation)

        with st.expander("FINANCIAL HISTORY", expanded=False):
            _render_financial_history_content()


def _set_database_update_message(message: str) -> None:
    st.session_state[_SESSION_DB_UPDATE_MESSAGE] = message


def _render_database_update_message() -> None:
    message = st.session_state.get(_SESSION_DB_UPDATE_MESSAGE)
    if message:
        st.success(message)


def _show_customer_upload_controls() -> None:
    st.markdown("##### Customers")

    st.download_button(
        label="Download Customer Template",
        data=build_customer_template_csv(),
        file_name="customer_quickbooks_template.csv",
        mime="text/csv",
        help=CUSTOMER_TEMPLATE_HELP,
        key="finance_download_customer_template",
    )

    customer_file = st.file_uploader(
        "Customer file (NAME CUSTOMER, BDM)",
        type=["csv", "xlsx", "xls"],
        help=CUSTOMER_FILE_HELP,
        key="finance_upload_customer",
    )

    if customer_file is not None:
        sig = _file_signature(customer_file)
        if st.session_state.get(_SESSION_CUSTOMER_SIG) != sig:
            try:
                with st.spinner(f"Reading {customer_file.name}…"):
                    raw_customer = parse_customer_file(
                        customer_file.getvalue(),
                        filename=customer_file.name or "",
                    )
                ok, errors = validate_customer_df(raw_customer)
                if not ok:
                    st.session_state.pop(_SESSION_CUSTOMER_PENDING, None)
                    st.session_state.pop(_SESSION_CUSTOMER_SIG, None)
                    st.error("Could not load the customer file. Fix the issues below:")
                    for msg in errors:
                        st.markdown(f"- {msg}")
                else:
                    st.session_state[_SESSION_CUSTOMER_PENDING] = raw_customer
                    st.session_state[_SESSION_CUSTOMER_SIG] = sig
                    st.success(f"Customers: **{len(raw_customer):,}** rows loaded.")
            except Exception as error:
                st.session_state.pop(_SESSION_CUSTOMER_PENDING, None)
                st.session_state.pop(_SESSION_CUSTOMER_SIG, None)
                st.error(f"Could not read the customer file: {error}")

    pending = st.session_state.get(_SESSION_CUSTOMER_PENDING)
    if pending is not None:
        if st.button(
            "Update Customer Database",
            type="primary",
            key="finance_update_customer",
        ):
            try:
                with st.spinner("Updating Customers"):
                    updated = upsert_customer_rows(pending)
                st.session_state.pop(_SESSION_CUSTOMER_PENDING, None)
                st.session_state.pop(_SESSION_CUSTOMER_SIG, None)
                _clear_analysis_outputs()
                _set_database_update_message(
                    f"Customer database updated successfully: **{updated:,}** record(s)."
                )
                st.rerun()
            except Exception as error:
                st.error(f"Could not update customers: {error}")


def _show_newcustomer_by_bdm_upload_controls() -> None:
    st.markdown("##### New customers by BDM")

    st.download_button(
        label="Download New Customer Template",
        data=build_newcustomer_by_bdm_template_csv(),
        file_name="newcustomer_by_bdm_template.csv",
        mime="text/csv",
        help=NEWCUSTOMER_TEMPLATE_HELP,
        key="finance_download_newcustomer_template",
    )

    newcustomer_file = st.file_uploader(
        "New customer file (NAME CUSTOMER, BDM, YEAR, MONTH, AMOUNT)",
        type=["csv", "xlsx", "xls"],
        help=NEWCUSTOMER_FILE_HELP,
        key="finance_upload_newcustomer_by_bdm",
    )

    if newcustomer_file is not None:
        sig = _file_signature(newcustomer_file)
        if st.session_state.get(_SESSION_NEWCUSTOMER_SIG) != sig:
            try:
                with st.spinner(f"Reading {newcustomer_file.name}…"):
                    raw_newcustomer = parse_newcustomer_by_bdm_file(
                        newcustomer_file.getvalue(),
                        filename=newcustomer_file.name or "",
                    )
                ok, errors = validate_newcustomer_by_bdm_upload_df(raw_newcustomer)
                if not ok:
                    st.session_state.pop(_SESSION_NEWCUSTOMER_PENDING, None)
                    st.session_state.pop(_SESSION_NEWCUSTOMER_SIG, None)
                    st.error("Could not load the new-customer file. Fix the issues below:")
                    for msg in errors:
                        st.markdown(f"- {msg}")
                else:
                    st.session_state[_SESSION_NEWCUSTOMER_PENDING] = raw_newcustomer
                    st.session_state[_SESSION_NEWCUSTOMER_SIG] = sig
                    st.success(
                        f"New customers: **{len(raw_newcustomer):,}** rows loaded."
                    )
            except Exception as error:
                st.session_state.pop(_SESSION_NEWCUSTOMER_PENDING, None)
                st.session_state.pop(_SESSION_NEWCUSTOMER_SIG, None)
                st.error(f"Could not read the new-customer file: {error}")

    pending = st.session_state.get(_SESSION_NEWCUSTOMER_PENDING)
    if pending is not None:
        if st.button(
            "Update New Customer Database",
            type="primary",
            key="finance_update_newcustomer_by_bdm",
        ):
            try:
                with st.spinner("Updating new customers by BDM…"):
                    updated = upsert_newcustomer_by_bdm_upload_rows(pending)
                st.session_state.pop(_SESSION_NEWCUSTOMER_PENDING, None)
                st.session_state.pop(_SESSION_NEWCUSTOMER_SIG, None)
                _clear_analysis_outputs()
                _set_database_update_message(
                    "New customer database updated successfully: "
                    f"**{updated:,}** record(s) in ``quickbooks_newcustomer_by_bdm``."
                )
                st.rerun()
            except Exception as error:
                st.error(f"Could not update new customers: {error}")


def _show_budget_upload_controls() -> None:
    st.markdown("##### Budget")

    st.download_button(
        label="Download Budget Template",
        data=build_budget_template_csv(),
        file_name="budget_template.csv",
        mime="text/csv",
        help=BUDGET_TEMPLATE_HELP,
        key="finance_download_budget_template",
    )

    budget_file = st.file_uploader(
        "Budget file (BL, BUDGET, MONTH, YEAR)",
        type=["csv", "xlsx", "xls"],
        help=BUDGET_FILE_HELP,
        key="finance_upload_budget",
    )

    if budget_file is not None:
        sig = _file_signature(budget_file)
        if st.session_state.get(_SESSION_BUDGET_SIG) != sig:
            try:
                with st.spinner(f"Reading {budget_file.name}…"):
                    raw_budget = parse_budget_file(
                        budget_file.getvalue(),
                        filename=budget_file.name or "",
                    )
                ok, errors = validate_budget_df(raw_budget)
                if not ok:
                    st.session_state.pop(_SESSION_BUDGET_PENDING, None)
                    st.session_state.pop(_SESSION_BUDGET_SIG, None)
                    st.error("Could not load the budget file. Fix the rows below:")
                    for msg in errors:
                        st.markdown(f"- {msg}")
                else:
                    st.session_state[_SESSION_BUDGET_PENDING] = raw_budget
                    st.session_state[_SESSION_BUDGET_SIG] = sig
                    st.success(f"Budget: **{len(raw_budget):,}** rows loaded.")
            except Exception as error:
                st.session_state.pop(_SESSION_BUDGET_PENDING, None)
                st.session_state.pop(_SESSION_BUDGET_SIG, None)
                st.error(f"Could not read the budget file: {error}")

    pending = st.session_state.get(_SESSION_BUDGET_PENDING)

    if pending is not None:
        ui.render_finance_dataframe(
            pending_budget_to_display(pending),
            label_column="BL",
            download_label="Download pending budget (CSV)",
            download_file_name="pending_budget.csv",
            download_key="finance_download_pending_budget",
            download_df=pending,
        )
        if st.button(
            "Update Budget",
            type="primary",
            key="finance_update_budget",
        ):
            try:
                with st.spinner("Updating budget table…"):
                    updated = upsert_budget_rows(pending)
                st.session_state.pop(_SESSION_BUDGET_PENDING, None)
                st.session_state.pop(_SESSION_BUDGET_SIG, None)
                _clear_analysis_outputs()
                _set_database_update_message(
                    f"Budget database updated successfully: **{updated:,}** record(s)."
                )
                st.rerun()
            except Exception as error:
                st.error(f"Could not update the budget: {error}")


def _show_analytics_rebuild_controls() -> None:
    st.markdown("##### QuickBooks analytics")
    st.caption(
        "Rebuilds quickbooks_analytics, quickbooks_customer_analytics, "
        "quickbooks_customer_bl_analytics, quickbooks_commercial_ytd, "
        "quickbooks_newcustomer_by_bdm, and quickbooks_newcustomer_summary_by_bdm "
        "from the current quickbooks table. "
        "Use after a historical quickbooks load when analytics tables were not updated."
    )
    if st.button(
        "Refresh analytics from quickbooks",
        key="finance_refresh_qb_analytics",
    ):
        try:
            with st.spinner("Rebuilding QuickBooks analytics…"):
                counts = refresh_all_quickbooks_derived_analytics_from_scratch()
            _set_database_update_message(
                "QuickBooks analytics rebuilt successfully: "
                f"**{counts['quickbooks_analytics']:,}** BL rows, "
                f"**{counts['quickbooks_customer_analytics']:,}** customer rows, "
                f"**{counts['quickbooks_customer_bl_analytics']:,}** customer BL rows, "
                f"**{counts['quickbooks_commercial_ytd']:,}** commercial YTD rows, "
                f"**{counts['quickbooks_newcustomer_by_bdm']:,}** new-customer rows, "
                f"**{counts['quickbooks_newcustomer_summary_by_bdm']:,}** summary rows, "
                f"**{counts.get('quickbooks_newcustomer_bl_distribution', 0):,}** BL-distribution rows "
                f"({counts['periods_discovered']:,} months in quickbooks)."
            )
            _clear_analysis_outputs()
            st.rerun()
        except Exception as error:
            st.error(f"Could not rebuild analytics: {error}")


def _session_files_ready() -> bool:
    return (
        _SESSION_BJ in st.session_state
        and _SESSION_QL in st.session_state
        and _primus_loaded_in_session()
        and _SESSION_DRAYAGE_QUOTES in st.session_state
        and _SESSION_FTL_QUOTES in st.session_state
    )


def _init_analysis_month_default() -> None:
    month_options = available_month_options()
    if not month_options:
        return
    if st.session_state.get("finance_services_month"):
        return
    st.session_state["finance_services_month"] = resolve_default_analysis_period(
        month_options,
        selected_label=None,
    )


def _get_analysis_period() -> tuple[int, int, str]:
    month_options = available_month_options()
    if not month_options:
        st.warning("No months available in the snapshot. Run the services ETL.")
        st.stop()

    _init_analysis_month_default()
    labels = [label for _, _, label in month_options]
    selected_label = st.session_state.get("finance_services_month")
    if selected_label not in labels:
        selected_label = labels[0]
        st.session_state["finance_services_month"] = selected_label
    selected = next(item for item in month_options if item[2] == selected_label)
    return selected[0], selected[1], selected_label


def _execute_finance_analysis(
    *,
    year_sel: int,
    month_sel: int,
    selected_label: str,
    sync_full_file: bool,
) -> None:
    pipeline_tracker = FinanceAnalysisPipelineTracker(
        period_label=selected_label,
        triggered_by="streamlit_analysis",
    )
    qb_sync = None
    inserted_qb = 0
    primus_aprobado = 0.0
    primus_en_ejecucion = 0.0
    primus_ftl_aprobado = 0.0
    primus_ftl_en_ejecucion = 0.0
    primus_detail = None
    enriched = pd.DataFrame()
    customer_missing: list[str] = []
    customer_summary = None

    try:
        progress = st.status("Running analysis…", expanded=True)
        pipeline_tracker.on_line = progress.write

        pipeline_tracker.start("consolidate")
        consolidated = _consolidated_from_session_or_db()
        if consolidated.empty:
            raise ValueError(
                "No QuickBooks register in session or database. "
                "Upload Blue Jay and Quick Logistics files, or sync quickbooks first."
            )
        pipeline_tracker.complete("consolidate", rows=len(consolidated))

        pipeline_tracker.start("enrich_customers")
        enriched, customer_missing, customer_summary, _customer_bl_summary = (
            enrich_consolidated_with_customers(
                consolidated,
                year=year_sel,
                month=month_sel,
            )
        )
        pipeline_tracker.complete("enrich_customers", rows=len(enriched))

        def _report_progress(message: str) -> None:
            progress.write(message)

        pipeline_tracker.start("quickbooks")
        using_session_registers = (
            _SESSION_BJ in st.session_state and _SESSION_QL in st.session_state
        )
        try:
            if using_session_registers:
                if sync_full_file:
                    qb_source = enriched
                else:
                    qb_source = filter_register_for_period(
                        enriched,
                        year=year_sel,
                        month=month_sel,
                    )
                row_count = len(qb_source) if qb_source is not None else 0
                progress.write(
                    f"Syncing QuickBooks ({row_count:,} rows"
                    f"{' — full file' if sync_full_file else ''})…"
                )
                qb_sync = sync_quickbooks_register(
                    qb_source,
                    on_progress=_report_progress,
                )
                inserted_qb = qb_sync.inserted
                pipeline_tracker.complete("quickbooks", rows=inserted_qb)
            else:
                qb_sync = None
                inserted_qb = 0
                pipeline_tracker.skip(
                    "quickbooks",
                    reason="Using existing quickbooks snapshot from database",
                )
        except Exception as db_error:
            inserted_qb = 0
            pipeline_tracker.fail("quickbooks", _finance_db_error_message(db_error))
            progress.warning(
                f"Could not save to quickbooks: {_finance_db_error_message(db_error)}"
            )
            pipeline_tracker.skip_remaining(
                (
                    "quickbooks_analytics",
                    "quickbooks_customer_analytics",
                    "quickbooks_customer_bl_analytics",
                    "quickbooks_commercial_ytd",
                    "quickbooks_newcustomer_by_bdm",
                    "quickbooks_newcustomer_summary_by_bdm",
                    "quickbooks_newcustomer_bl_distribution",
                ),
                reason="Skipped — quickbooks sync failed",
            )
        else:
            if using_session_registers:
                st.session_state["finance_quickbooks_db_inserted"] = inserted_qb
                if sync_full_file and qb_sync is not None:
                    analytics_periods = qb_sync.affected_periods
                else:
                    analytics_periods = frozenset({(year_sel, month_sel)})
            else:
                analytics_periods = frozenset({(year_sel, month_sel)})
            try:
                refresh_quickbooks_derived_with_tracker(
                    pipeline_tracker,
                    affected_periods=analytics_periods,
                )
            except Exception as db_error:
                progress.warning(
                    "QuickBooks saved; could not refresh all analytics tables: "
                    f"{_finance_db_error_message(db_error)}"
                )

        pipeline_tracker.start("primus")
        try:
            primus_raw = load_primus_dataframe()
        except Exception as db_error:
            pipeline_tracker.fail("primus", _finance_db_error_message(db_error))
            progress.warning(
                f"Could not load Primus from database: {_finance_db_error_message(db_error)}"
            )
            pipeline_tracker.skip(
                "primus_analytics",
                reason="Skipped — primus load failed",
            )
        else:
            if primus_raw.empty:
                pipeline_tracker.fail("primus", "Primus table is empty")
                pipeline_tracker.skip(
                    "primus_analytics",
                    reason="Skipped — no Primus rows in database",
                )
            else:
                pipeline_tracker.complete("primus", rows=len(primus_raw))
                pipeline_tracker.start("primus_analytics")
                try:
                    analytics_rows = refresh_primus_analytics(primus_raw)
                    pipeline_tracker.complete("primus_analytics", rows=analytics_rows)
                except Exception as db_error:
                    pipeline_tracker.fail(
                        "primus_analytics",
                        _finance_db_error_message(db_error),
                    )
                    progress.warning(
                        "Could not refresh primus_analytics: "
                        f"{_finance_db_error_message(db_error)}"
                    )
                primus_aprobado, primus_en_ejecucion = summarize_primus_for_income_matrix(
                    primus_raw
                )
                primus_ftl_aprobado, primus_ftl_en_ejecucion = (
                    summarize_primus_ftl_for_income_matrix(primus_raw)
                )
                primus_detail = build_primus_validation_detail(primus_raw)
                st.session_state[_SESSION_PRIMUS_APROBADO] = primus_aprobado
                st.session_state[_SESSION_PRIMUS_EJECUCION] = primus_en_ejecucion
                st.session_state[_SESSION_PRIMUS_DETAIL] = primus_detail

        drayage_df = st.session_state.get(_SESSION_DRAYAGE_QUOTES)
        ftl_df = st.session_state.get(_SESSION_FTL_QUOTES)
        if drayage_df is not None and ftl_df is not None:
            pipeline_tracker.start("quotes_consolidated")
            try:
                quotes_rows = sync_quotes_for_analysis_period(
                    drayage_df=drayage_df,
                    ftl_df=ftl_df,
                    year=year_sel,
                    month=month_sel,
                )
                pipeline_tracker.complete("quotes_consolidated", rows=quotes_rows)
            except Exception as db_error:
                pipeline_tracker.fail(
                    "quotes_consolidated",
                    _finance_db_error_message(db_error),
                )
                progress.warning(
                    "Could not save quotes to database: "
                    f"{_finance_db_error_message(db_error)}"
                )
        else:
            if quotes_consolidated_has_period(year_sel, month_sel):
                pipeline_tracker.skip(
                    "quotes_consolidated",
                    reason="Using existing quotes from database",
                )
            else:
                pipeline_tracker.skip(
                    "quotes_consolidated",
                    reason="Drayage and FTL quote files required in session",
                )

        pipeline_tracker.start("budget_compliance")
        result = run_services_summary(
            year=year_sel,
            month=month_sel,
            primus_aprobado=primus_aprobado,
            primus_en_ejecucion=primus_en_ejecucion,
            primus_ftl_aprobado=primus_ftl_aprobado,
            primus_ftl_en_ejecucion=primus_ftl_en_ejecucion,
            primus_detail=primus_detail,
            consolidated_register=enriched,
        )
        result.customer_missing = customer_missing
        result.customer_month_summary = customer_summary
        try:
            result.primus_analytics = load_primus_analytics_dataframe()
        except Exception:
            result.primus_analytics = None
        try:
            refresh_quickapp_analytics_for_period(
                result.bi_smart_used_in_matrix,
                year=year_sel,
                month=month_sel,
            )
            refresh_quickapp_service_classification_for_period(
                result.bi_smart_month_raw,
                year=year_sel,
                month=month_sel,
            )
            result.quickapp_analytics = load_quickapp_analytics_dataframe(
                year=year_sel,
                month=month_sel,
            )
            result.quickapp_service_classification = (
                load_quickapp_service_classification_dataframe(
                    year=year_sel,
                    month=month_sel,
                )
            )
            result.quickapp_fecha_solicitud_through = analysis_fecha_solicitud_through_date()
        except Exception as db_error:
            progress.warning(
                "Budget Compliance ready; could not refresh QuickApp tables: "
                f"{_finance_db_error_message(db_error)}"
            )
            result.quickapp_analytics = None
            result.quickapp_service_classification = None
        pipeline_tracker.complete(
            "budget_compliance",
            rows=len(result.matrix) if result.matrix is not None else 0,
        )

        st.session_state[_SESSION_SERVICES_SUMMARY] = result.matrix
        st.session_state[_SESSION_SERVICES_VALIDATION] = result
        st.session_state[_SESSION_SERVICES_PERIOD] = selected_label
        if not enriched.empty:
            st.session_state[_SESSION_ANALYSIS] = enriched

        pipeline_tracker.finalize()
        st.session_state[_SESSION_ANALYSIS_PIPELINE] = (
            pipeline_tracker.to_session_payload()
        )
        _cached_budget_compliance.clear()
        _cached_finance_refresh_token.clear()
        progress.update(label="Analysis completed.", state="complete")
        st.success("Analysis completed.")
    except Exception as error:
        pipeline_tracker.fail("budget_compliance", _finance_db_error_message(error))
        pipeline_tracker.finalize()
        st.session_state[_SESSION_ANALYSIS_PIPELINE] = (
            pipeline_tracker.to_session_payload()
        )
        st.error(f"Could not complete the analysis: {_finance_db_error_message(error)}")


def _show_system_files_tab() -> None:
    """Loaders secuenciales: Blue Jay → Quick Logistics → Primus → Drayage → FTL."""
    col_bj, col_ql, col_primus = st.columns(3)

    with col_bj:
        file_blue_jay = st.file_uploader(
            "File Blue Jay Trucking",
            type=["csv", "xlsx", "xls"],
            help=FINANCE_FILE_HELP,
            key="finance_upload_blue_jay",
        )

    if file_blue_jay is not None:
        sig = _file_signature(file_blue_jay)
        if st.session_state.get(_SIG_BJ) != sig:
            bj_result, bj_error = _parse_register_upload(file_blue_jay)
            if bj_error:
                st.error(f"Blue Jay: {bj_error}")
                st.session_state.pop(_SESSION_BJ, None)
                st.session_state.pop(_SIG_BJ, None)
            elif bj_result is not None:
                st.session_state[_SESSION_BJ] = bj_result.dataframe
                st.session_state[_SIG_BJ] = sig
                _clear_downstream_from_blue_jay()
                st.success(f"Blue Jay: **{len(bj_result.dataframe):,}** rows loaded.")

    bj_ok = _SESSION_BJ in st.session_state

    with col_ql:
        file_quick = st.file_uploader(
            "File Quick Logistics",
            type=["csv", "xlsx", "xls"],
            help=FINANCE_FILE_HELP,
            key="finance_upload_quick_logistics",
            disabled=not bj_ok,
        )
        if not bj_ok:
            st.caption("Load Blue Jay first.")

    if file_quick is not None and bj_ok:
        sig = _file_signature(file_quick)
        if st.session_state.get(_SIG_QL) != sig:
            ql_result, ql_error = _parse_register_upload(file_quick)
            if ql_error:
                st.error(f"Quick Logistics: {ql_error}")
                st.session_state.pop(_SESSION_QL, None)
                st.session_state.pop(_SIG_QL, None)
            elif ql_result is not None:
                st.session_state[_SESSION_QL] = ql_result.dataframe
                st.session_state[_SIG_QL] = sig
                _clear_downstream_from_quick()
                st.success(f"Quick Logistics: **{len(ql_result.dataframe):,}** rows loaded.")

    ql_ok = _SESSION_QL in st.session_state

    with col_primus:
        file_primus = st.file_uploader(
            "File Primus",
            type=["csv", "xlsx", "xls", "txt"],
            help=PRIMUS_FILE_HELP,
            key="finance_upload_primus",
            disabled=not ql_ok,
        )
        if not ql_ok:
            st.caption("Load Quick Logistics first.")

    if file_primus is not None and ql_ok:
        sig = _file_signature(file_primus)
        if st.session_state.get(_SIG_PRIMUS) != sig:
            primus_error = _parse_primus_upload(file_primus)
            if primus_error:
                st.error(f"Primus: {primus_error}")
                st.session_state.pop(_SIG_PRIMUS, None)
            else:
                st.session_state[_SIG_PRIMUS] = sig
                _clear_downstream_from_primus()
                row_count = st.session_state.get("finance_primus_row_count", 0)
                synced = st.session_state.get("finance_primus_db_inserted", 0)
                db_error = st.session_state.get("finance_primus_db_error")
                if db_error:
                    st.warning(
                        f"Primus parsed ({row_count:,} rows) but database sync failed: {db_error}"
                    )
                else:
                    st.success(
                        f"Primus: **{row_count:,}** rows loaded and synced to database "
                        f"(**{synced:,}** BOL#)."
                    )

    primus_ok = _primus_loaded_in_session()

    col_drayage, col_ftl = st.columns(2)
    with col_drayage:
        st.download_button(
            label="Download Drayage Quotes Template",
            data=build_drayage_quotes_template_csv(),
            file_name="drayage_quotes_template.csv",
            mime="text/csv",
            help=DRAYAGE_QUOTES_TEMPLATE_HELP,
            key="finance_download_drayage_quotes_template",
            disabled=not primus_ok,
        )
        file_drayage = st.file_uploader(
            "File Drayage Quotes",
            type=["csv", "xlsx", "xls"],
            help=DRAYAGE_QUOTES_FILE_HELP,
            key="finance_upload_drayage_quotes",
            disabled=not primus_ok,
        )
        if not primus_ok:
            st.caption("Load Primus first.")

    if file_drayage is not None and primus_ok:
        sig = _file_signature(file_drayage)
        if st.session_state.get(_SIG_DRAYAGE) != sig:
            drayage_error = _parse_drayage_quotes_upload(file_drayage)
            if drayage_error:
                st.error(f"Drayage Quotes: {drayage_error}")
                st.session_state.pop(_SIG_DRAYAGE, None)
            else:
                st.session_state[_SIG_DRAYAGE] = sig
                _clear_downstream_from_drayage()
                row_count = len(st.session_state[_SESSION_DRAYAGE_QUOTES])
                st.success(f"Drayage Quotes: **{row_count:,}** rows loaded.")

    drayage_ok = _SESSION_DRAYAGE_QUOTES in st.session_state

    with col_ftl:
        st.download_button(
            label="Download FTL Quotes Template",
            data=build_ftl_quotes_template_csv(),
            file_name="ftl_quotes_template.csv",
            mime="text/csv",
            help=FTL_QUOTES_TEMPLATE_HELP,
            key="finance_download_ftl_quotes_template",
            disabled=not drayage_ok,
        )
        file_ftl = st.file_uploader(
            "File FTL Quotes",
            type=["csv", "xlsx", "xls"],
            help=FTL_QUOTES_FILE_HELP,
            key="finance_upload_ftl_quotes",
            disabled=not drayage_ok,
        )
        if not drayage_ok:
            st.caption("Load Drayage Quotes first.")

    if file_ftl is not None and drayage_ok:
        sig = _file_signature(file_ftl)
        if st.session_state.get(_SIG_FTL) != sig:
            ftl_error = _parse_ftl_quotes_upload(file_ftl)
            if ftl_error:
                st.error(f"FTL Quotes: {ftl_error}")
                st.session_state.pop(_SIG_FTL, None)
            else:
                st.session_state[_SIG_FTL] = sig
                _clear_analysis_outputs()
                row_count = len(st.session_state[_SESSION_FTL_QUOTES])
                st.success(f"FTL Quotes: **{row_count:,}** rows loaded.")

    all_files_ready = _session_files_ready()

    st.markdown("---")
    with st.expander("Summary rules (conditions)", expanded=False):
        st.markdown(
            f"""
            - **BUDGET:** tabla ``budget`` por **BL**, mes y año del análisis (columna antes de FACTURADO).
            - **FACTURADO (Quick Books):** suma de **Amount** por **Business Line**
              (**Warehouse Quick** → {BL_WH_QUICK}; **Warehouse Leasing** no se registra).
            - **QuickApp:** columnas APROBADO / FINALIZADO / EN EJECUCIÓN (tabla local, ETL 05:00).
            - **Primus:** **Mode = LTL** → {BL_LTL}; **Mode = FULL TRUCKLOAD** → {BL_FTL}.
              Excluye INVOICED y CANCELED BY CARRIER. READY TO INVOICE → APROBADO NO FACTURADO;
              demás estados válidos → EN EJECUCIÓN.
            - **TOTAL ACUMULADO:** suma de FACTURADO + APROBADO + FINALIZADO + EN EJECUCIÓN por fila.
            - **% CUMPLIMIENTO:** TOTAL ACUMULADO / BUDGET por fila.
            - **PROMEDIO DIA:** TOTAL ACUMULADO / Cutoff Days del mes.
            """
        )

    month_options = available_month_options()
    if not month_options:
        st.warning("No months available in the snapshot. Run the services ETL.")
        return

    using_session_files = _session_files_ready()
    db_inputs_ready = False
    try:
        db_inputs_ready = (
            finance_table_has_rows("quickbooks")
            and finance_table_has_rows("primus")
        )
    except Exception:
        db_inputs_ready = False
    inputs_ready = _analysis_inputs_ready()

    sync_full_file = st.checkbox(
        "Sync full uploaded file to database (slower; updates all dates in files)",
        value=False,
        help=(
            "When unchecked, only the selected analysis month is written to quickbooks "
            "and analytics tables are recalculated for that month. "
            "When checked, large files are synced month-by-month; progress appears "
            "in the status panel during Analysis."
        ),
        key="finance_sync_full_file",
        disabled=not using_session_files,
    )

    run_analysis = st.button(
        "Analysis",
        type="primary",
        disabled=not inputs_ready,
        help=(
            "Upload all five files in this session, or ensure QuickBooks and Primus "
            "snapshots already exist in PostgreSQL."
        ),
        key="finance_run_analysis",
    )

    if run_analysis and inputs_ready:
        year_sel, month_sel, selected_label = _get_analysis_period()
        _execute_finance_analysis(
            year_sel=year_sel,
            month_sel=month_sel,
            selected_label=selected_label,
            sync_full_file=bool(st.session_state.get("finance_sync_full_file")),
        )
    elif not inputs_ready:
        if finance_db_has_view_data():
            st.info(
                "QuickBooks and Primus must exist in PostgreSQL to run Analysis without "
                "uploading files. Upload files below to refresh snapshots first."
            )
        else:
            st.info(
                "No finance snapshots in the database yet. Upload the five files below "
                "and click **Analysis**, or load QuickBooks and Primus into PostgreSQL first."
            )
    elif using_session_files:
        st.caption(
            "Files loaded in this session. Click **Analysis** to sync Quick Books "
            "and refresh Budget Compliance."
        )
    elif db_inputs_ready:
        st.caption(
            "Using QuickBooks and Primus from PostgreSQL. Click **Analysis** to refresh "
            "Budget Compliance for the sidebar analysis month."
        )


def _show_database_update_tab() -> None:
    """Budget, customers, new customers y rebuild de analytics QuickBooks."""
    col_budget, col_customers, col_newcustomer = st.columns(3)
    with col_budget:
        _show_budget_upload_controls()
    with col_customers:
        _show_customer_upload_controls()
    with col_newcustomer:
        _show_newcustomer_by_bdm_upload_controls()
    with st.expander("QuickBooks analytics rebuild", expanded=False):
        _show_analytics_rebuild_controls()
    _render_database_update_message()


def _show_file_upload_section() -> None:
    ui.section_title("UPLOADS")
    with st.expander("FILE UPLOAD", expanded=False):
        tab_system, tab_database = st.tabs(["System Files", "Database Update"])
        with tab_system:
            _show_system_files_tab()
        with tab_database:
            _show_database_update_tab()
        _render_analysis_pipeline_panel()


def _render_history_budget_table() -> None:
    _current_year = pd.Timestamp.now().year
    _year_options = ["All"] + [str(y) for y in range(2020, _current_year + 2)]
    _month_options = [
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
    ]
    f1, f2, f3 = st.columns(3)
    with f1:
        history_year_filter = st.selectbox(
            "Year",
            _year_options,
            index=0,
            key="finance_history_filter_year",
        )
    with f2:
        history_month_filter = st.selectbox(
            "Month",
            _month_options,
            key="finance_history_filter_month",
        )
    with f3:
        history_period_filter = st.selectbox(
            "Period",
            ["All", "Q1", "Q2", "Q3", "Q4"],
            key="finance_history_filter_period",
        )

    try:
        history_display = build_budget_history_display(
            year_filter=history_year_filter,
            month_filter=history_month_filter,
            period_filter=history_period_filter,
        )
    except Exception as error:
        st.error(f"Could not load budget history: {error}")
        history_display = pd.DataFrame()

    if history_display.empty:
        st.info("No budget or invoiced data for the selected filters.")
    else:
        ui.render_finance_dataframe(
            history_display,
            label_column="BL",
            download_label="Download history budget (CSV)",
            download_file_name="history_budget.csv",
            download_key="finance_download_history_budget",
        )



def _show_finance_indicators(
    *,
    year_sel: int,
    month_sel: int,
    selected_label: str,
    display_validation: ServicesSummaryResult | None,
) -> None:
    if display_validation is not None:
        if (
            display_validation.quickapp_analytics is None
            or display_validation.quickapp_service_classification is None
        ):
            display_validation = attach_quickapp_details(
                display_validation,
                year=year_sel,
                month=month_sel,
            )
        _show_budget_compliance_section(
            year_sel=year_sel,
            month_sel=month_sel,
            validation=display_validation,
        )
        _render_commercial_performance_ytd_section(
            year_sel=year_sel,
            month_sel=month_sel,
        )
        _render_customers_summary_section(
            year_sel=year_sel,
            month_sel=month_sel,
        )
        _render_quotes_section(
            year_sel=year_sel,
            month_sel=month_sel,
        )
        _show_files_detail_section(
            display_validation,
            period_label=selected_label,
            year_sel=year_sel,
            month_sel=month_sel,
        )
        return

    if finance_db_has_view_data():
        st.info(
            f"No Budget Compliance data for **{selected_label}**. "
            "Other sections below may still show persisted analytics or quotes."
        )
    else:
        st.info(
            "No finance snapshots in the database yet. Expand **UPLOADS** at the bottom "
            "to load source files for the first time."
        )

    _render_commercial_performance_ytd_section(
        year_sel=year_sel,
        month_sel=month_sel,
    )
    _render_customers_summary_section(
        year_sel=year_sel,
        month_sel=month_sel,
    )
    _render_quotes_section(
        year_sel=year_sel,
        month_sel=month_sel,
    )


def _maybe_fallback_analysis_period(
    *,
    year_sel: int,
    month_sel: int,
    selected_label: str,
    display_validation: ServicesSummaryResult | None,
) -> tuple[int, int, str, ServicesSummaryResult | None] | None:
    """Auto-select last analysis month when the chosen period has no matrix."""
    if display_validation is None:
        return None
    pivot = display_validation.matrix
    if pivot is not None and not pivot.empty:
        return None
    if not finance_db_has_view_data():
        return None

    last_period = load_last_analysis_period()
    if last_period is None or last_period == (year_sel, month_sel):
        return None

    fallback_label = f"{calendar.month_name[last_period[1]]} {last_period[0]}"
    fallback_key = f"{last_period[0]}-{last_period[1]}"
    if st.session_state.get("_finance_period_auto_fallback") == fallback_key:
        return None

    st.session_state["finance_services_month"] = fallback_label
    st.session_state["_finance_period_auto_fallback"] = fallback_key
    st.info(
        f"No data for **{selected_label}**. "
        f"Switching to the last available analysis period: **{fallback_label}**."
    )
    st.rerun()
    return None


if st.sidebar.button("Refresh PostgreSQL data", key="finance_refresh_postgres"):
    _cached_budget_compliance.clear()
    _cached_finance_refresh_token.clear()
    _cached_finance_data_status.clear()
    _clear_finance_pptx_session()
    st.rerun()

year_sel, month_sel, selected_label = _get_analysis_period()
_refresh_token = _cached_finance_refresh_token()

_render_finance_data_banner(_refresh_token)

_render_database_snapshot_status()

session_validation: ServicesSummaryResult | None = st.session_state.get(
    _SESSION_SERVICES_VALIDATION
)
session_period = st.session_state.get(_SESSION_SERVICES_PERIOD)
if session_validation is not None and session_period == selected_label:
    display_validation = session_validation
else:
    display_validation = _cached_budget_compliance(
        year_sel,
        month_sel,
        _refresh_token,
    )

_maybe_fallback_analysis_period(
    year_sel=year_sel,
    month_sel=month_sel,
    selected_label=selected_label,
    display_validation=display_validation,
)

_show_finance_indicators(
    year_sel=year_sel,
    month_sel=month_sel,
    selected_label=selected_label,
    display_validation=display_validation,
)

_show_file_upload_section()

_render_finance_pptx_sidebar(
    year_sel=year_sel,
    month_sel=month_sel,
    refresh_token=_refresh_token,
    display_validation=display_validation,
)

