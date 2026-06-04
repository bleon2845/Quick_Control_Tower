"""Finances: carga de archivos, Business Line y resumen de ingresos."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.colors import qualitative

import utils.ui as ui
from services.finance_business_line import run_finance_analysis
from services.finance_db import insert_new_primus, insert_new_quickbooks
from services.finance_quickbooks_analytics import refresh_quickbooks_analytics
from services.finance_quickbooks_customer_analytics import (
    build_customer_history_display,
    merge_analysis_month_into_customer_analytics,
)
from services.finance_quickbooks_customer_bl_analytics import (
    build_customer_bl_history_display,
    merge_analysis_month_into_customer_bl_analytics,
)
from services.finance_primus_parser import (
    build_primus_contribution_summary,
    build_primus_validation_detail,
    parse_primus_file,
    summarize_primus_for_income_matrix,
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
from services.finance_bl_lines import BL_LTL, BL_WH_QUICK, INCOME_ROWS
from services.finance_compliance_history import (
    build_ytd_executed_by_bl,
    compliance_growth_alerts,
    ytd_executed_for_display,
    ytd_executed_long_for_chart,
)
from services.finance_services_summary import (
    BUDGET_COMPLIANCE_DISPLAY_NAMES,
    COL_CUMPLIMIENTO,
    ServicesSummaryResult,
    available_month_options,
    bl_compliance_summary_for_display,
    budget_compliance_summary_totals,
    build_bi_smart_contribution_summary,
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

# --- Filtros sidebar (mismo patrón que Inbound / Outbound) ---
st.sidebar.markdown("### Filters")
_current_year = pd.Timestamp.now().year
_year_options = ["All"] + [str(y) for y in range(2020, _current_year + 2)]
year_filter = st.sidebar.selectbox("Year", _year_options, index=0, key="finance_filter_year")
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
    key="finance_filter_month",
)
period_filter = st.sidebar.selectbox(
    "Period",
    ["All", "Q1", "Q2", "Q3", "Q4"],
    key="finance_filter_period",
)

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
    "Primus export: row 1 discarded, headers on row 2. Uses BillTo Amount and Current Status."
)
BUDGET_TEMPLATE_HELP = (
    "Template with BL, BUDGET, MONTH, and YEAR columns. Fill BUDGET and upload the file."
)

_SESSION_BJ = "finance_df_blue_jay"
_SESSION_QL = "finance_df_quick_logistics"
_SESSION_PRIMUS_APROBADO = "finance_primus_aprobado"
_SESSION_PRIMUS_EJECUCION = "finance_primus_en_ejecucion"
_SESSION_PRIMUS_DETAIL = "finance_primus_detail"
_SESSION_PRIMUS_RAW = "finance_primus_raw_df"
_SESSION_ANALYSIS = "finance_analysis_df"
_SESSION_SERVICES_SUMMARY = "finance_services_summary_pivot"
_SESSION_SERVICES_PERIOD = "finance_services_summary_period"
_SESSION_SERVICES_VALIDATION = "finance_services_validation"
_SESSION_BUDGET_PENDING = "finance_budget_pending_df"
_SESSION_BUDGET_SIG = "finance_budget_upload_sig"
_SESSION_CUSTOMER_PENDING = "finance_customer_pending_df"
_SESSION_CUSTOMER_SIG = "finance_customer_upload_sig"

CUSTOMER_FILE_HELP = (
    "Required columns: "
    + ", ".join(CUSTOMER_COLUMNS)
    + ". NAME CUSTOMER must be unique within the file."
)
CUSTOMER_TEMPLATE_HELP = (
    "Template with NAME CUSTOMER and BDM columns. Fill and upload the file."
)

_SIG_BJ = "finance_sig_blue_jay"
_SIG_QL = "finance_sig_quick"
_SIG_PRIMUS = "finance_sig_primus"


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


def _parse_primus_upload(uploaded_file) -> str | None:
    try:
        with st.spinner(f"Processing {uploaded_file.name}…"):
            primus_df = parse_primus_file(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
            aprobado, en_ejecucion = summarize_primus_for_income_matrix(primus_df)
            detail = build_primus_validation_detail(primus_df)
        st.session_state[_SESSION_PRIMUS_APROBADO] = aprobado
        st.session_state[_SESSION_PRIMUS_EJECUCION] = en_ejecucion
        st.session_state[_SESSION_PRIMUS_DETAIL] = detail
        st.session_state[_SESSION_PRIMUS_RAW] = primus_df
        st.session_state["finance_primus_row_count"] = len(primus_df)
        try:
            inserted_primus = insert_new_primus(primus_df)
        except Exception as db_error:
            inserted_primus = 0
            st.session_state["finance_primus_db_error"] = str(db_error)
        else:
            st.session_state.pop("finance_primus_db_error", None)
        st.session_state["finance_primus_db_inserted"] = inserted_primus
        return None
    except Exception as error:
        st.session_state.pop(_SESSION_PRIMUS_APROBADO, None)
        st.session_state.pop(_SESSION_PRIMUS_EJECUCION, None)
        st.session_state.pop(_SESSION_PRIMUS_DETAIL, None)
        st.session_state.pop(_SESSION_PRIMUS_RAW, None)
        st.session_state.pop("finance_primus_db_inserted", None)
        return str(error)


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
        _SESSION_PRIMUS_RAW,
        _SIG_QL,
        _SIG_PRIMUS,
        "finance_primus_db_inserted",
    ):
        st.session_state.pop(key, None)
    _clear_analysis_outputs()


def _clear_downstream_from_quick() -> None:
    for key in (
        _SESSION_PRIMUS_APROBADO,
        _SESSION_PRIMUS_EJECUCION,
        _SESSION_PRIMUS_DETAIL,
        _SESSION_PRIMUS_RAW,
        _SIG_PRIMUS,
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


def _compliance_pct_cell_style(value: object) -> str:
    pct = parse_compliance_pct_label(str(value))
    if pct is None:
        return ""
    if pct < 80:
        return "color: #ff5c5c; font-weight: 700;"
    if pct < 95:
        return "color: #FDD402; font-weight: 700;"
    return "color: #4ade80; font-weight: 700;"


def _render_budget_compliance_summary_cards(pivot) -> None:
    totals = budget_compliance_summary_totals(pivot)
    c1, c2, c3, c4, c5 = st.columns(5)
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
            "COMPLIANCE",
            f"{format_number(totals['compliance'] * 100, decimals=2)}%",
        )


def _render_bl_compliance_summary_table(pivot) -> None:
    bl_summary = bl_compliance_summary_for_display(pivot)
    if bl_summary.empty:
        st.info("No business-line summary for this period.")
        return
    ui.render_finance_dataframe(
        bl_summary,
        label_column="BL",
        use_container_width=False,
        column_cell_style={_COMPLIANCE_DISPLAY_COL: _compliance_pct_cell_style},
    )


def _render_ytd_executed_section(
    *,
    year_sel: int,
    month_sel: int,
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

    ui.render_finance_dataframe(
        ytd_executed_for_display(ytd),
        label_column="BL",
        download_label="Download YTD by BL (CSV)",
        download_file_name=f"ytd_executed_{year_sel}.csv",
        download_key="finance_download_ytd_bl",
        download_df=ytd,
    )

    long_df = ytd_executed_long_for_chart(ytd)
    if not long_df.empty:
        fig = go.Figure()
        palette = tuple(qualitative.Plotly) + tuple(qualitative.Safe)
        month_order = [c for c in ytd.columns if c != "BL"]
        for idx, bl in enumerate(INCOME_ROWS):
            subset = long_df[long_df["BL"] == bl]
            if subset.empty:
                continue
            color = palette[idx % len(palette)]
            fig.add_trace(
                go.Bar(
                    name=bl,
                    x=subset["Month"],
                    y=subset["Executed"],
                    marker=dict(color=color),
                    hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y:,.0f}<extra></extra>",
                )
            )
        fig.update_layout(
            template="plotly_dark",
            barmode="stack",
            paper_bgcolor="#0A0A0A",
            plot_bgcolor="#111111",
            font=dict(color="#F5F5F5"),
            xaxis=dict(
                title="Month",
                categoryorder="array",
                categoryarray=month_order,
            ),
            yaxis=dict(title="Invoiced (QuickBooks)"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        st.plotly_chart(fig, use_container_width=True, key="finance_ytd_bl_stack")

    ytd_alerts, mom_alerts = compliance_growth_alerts(ytd, through_month=month_sel)
    if ytd_alerts:
        st.success("**Highest YTD growth (accumulated total):**  \n" + "  \n".join(ytd_alerts))
    if mom_alerts:
        st.warning("**Highest growth vs previous month:**  \n" + "  \n".join(mom_alerts))
    if not ytd_alerts and not mom_alerts:
        st.caption("No positive growth alerts for this period.")


@st.fragment
def _show_budget_compliance_section(
    *,
    year_sel: int,
    month_sel: int,
) -> None:
    ui.section_title("BUDGET COMPLIANCE")

    pivot = st.session_state[_SESSION_SERVICES_SUMMARY]
    _render_budget_compliance_summary_cards(pivot)

    metrics = compute_month_business_metrics(year_sel, month_sel)
    metrics_df = month_business_metrics_table(metrics)
    ui.render_finance_dataframe(
        metrics_df,
        label_column="",
        use_container_width=False,
        compact=True,
    )

    _render_bl_compliance_summary_table(pivot)

    with st.expander("Show budget compliance detail", expanded=False):
        display = matrix_for_display(pivot)
        ui.render_finance_dataframe(
            display,
            label_column="BL",
            download_label="Download Budget Compliance (CSV)",
            download_file_name=f"budget_compliance_{year_sel}_{month_sel:02d}.csv",
            download_key="finance_download_services_summary",
        )

    _render_ytd_executed_section(year_sel=year_sel, month_sel=month_sel)


def _show_detail_tables(validation: ServicesSummaryResult, *, period_label: str) -> None:
    ui.section_title("DETAIL TABLES")
    with st.expander("Show summary totals", expanded=False):
        st.markdown("##### Quick Books")
        st.caption("Register totals → **FACTURADO** column in Budget Compliance.")
        reg_detail = validation.register_facturado_detail
        if reg_detail is None or reg_detail.empty:
            st.info("No Quick Books totals available.")
        else:
            ui.render_exportable_dataframe(
                reg_detail,
                download_label="Download Quick Books totals (CSV)",
                download_file_name="quickbooks_totals.csv",
                download_key="finance_download_reg_detail",
            )

        st.markdown("##### QuickApp")
        st.caption(f"Database snapshot — **{period_label}**.")
        bi_summary = build_bi_smart_contribution_summary(validation.bi_smart_used_in_matrix)
        if bi_summary.empty:
            st.info("No QuickApp totals for this month.")
        else:
            ui.render_exportable_dataframe(
                bi_summary,
                download_label="Download QuickApp totals (CSV)",
                download_file_name="quickapp_totals.csv",
                download_key="finance_download_bi_summary",
            )

        st.markdown("##### Primus")
        st.caption(f"Totals → **{BL_LTL}** (APROBADO / EN EJECUCIÓN).")
        primus_detail = validation.primus_detail
        if primus_detail is None or primus_detail.empty:
            st.info("No Primus totals available.")
        else:
            primus_summary = build_primus_contribution_summary(primus_detail)
            ui.render_exportable_dataframe(
                primus_summary,
                download_label="Download Primus totals (CSV)",
                download_file_name="primus_totals.csv",
                download_key="finance_download_primus_summary",
            )

    with st.expander("Show customer summary", expanded=False):
        missing = validation.customer_missing or []
        if missing:
            st.warning(
                f"{len(missing):,} Name Customer value(s) not found in customer_quickbooks:"
            )
            ui.render_exportable_dataframe(
                pd.DataFrame({"Name Customer": missing}),
                download_label="Download missing customers (CSV)",
                download_file_name="missing_customers.csv",
                download_key="finance_download_missing_customers",
            )

        summary = validation.customer_month_summary
        if summary is None or summary.empty:
            st.info("No customer summary for the selected analysis month.")
        else:
            display = summary.copy()
            value_cols = [
                c for c in display.columns if c not in ("Name Customer", "BDM")
            ]
            for col in value_cols:
                display[col] = display[col].map(
                    lambda v: format_number(float(v or 0), decimals=0)
                    if pd.notna(v)
                    else "0"
                )
            ui.render_finance_dataframe(
                display,
                label_column="Name Customer",
                download_label="Download customer summary (CSV)",
                download_file_name="customer_summary.csv",
                download_key="finance_download_customer_summary",
                download_df=summary,
            )


def _show_file_quick_book(validation: ServicesSummaryResult) -> None:
    consolidated = validation.consolidated_register
    primus_detail = validation.primus_detail

    ui.section_title("FILE QUICK BOOK")
    with st.expander("Show source file details", expanded=False):
        st.markdown("##### Quick Books")
        st.caption(
            "Consolidated Blue Jay + Quick Logistics register with **Entity** and **Business Line**."
        )
        if consolidated is None or consolidated.empty:
            st.info("No consolidated register available.")
        else:
            ui.render_exportable_dataframe(
                _format_register_df(consolidated),
                download_label="Download Quick Books (CSV)",
                download_file_name="finance_quickbook_consolidated.csv",
                download_key="finance_download_quickbook",
                download_df=consolidated,
            )

        st.markdown("##### Primus")
        st.caption(
            "File detail with matrix mapping (**Fila resumen**, **Columna resumen**) "
            "before Budget Compliance totals."
        )
        if primus_detail is None or primus_detail.empty:
            st.info("No Primus detail available.")
        else:
            ui.render_exportable_dataframe(
                primus_detail,
                download_label="Download Primus detail (CSV)",
                download_file_name="finance_primus_detail.csv",
                download_key="finance_download_primus_detail",
            )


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
                st.success(f"**{updated:,}** customers updated.")
                st.rerun()
            except Exception as error:
                st.error(f"Could not update customers: {error}")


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
                st.success(f"Budget updated: **{updated:,}** record(s).")
                st.rerun()
            except Exception as error:
                st.error(f"Could not update the budget: {error}")


def _show_updates_section() -> None:
    ui.section_title("UPDATES")
    with st.expander("Budget and customer updates", expanded=False):
        col_budget, col_customers = st.columns(2)
        with col_budget:
            _show_budget_upload_controls()
        with col_customers:
            _show_customer_upload_controls()


def _render_history_budget_table() -> None:
    try:
        history_display = build_budget_history_display(
            year_filter=year_filter,
            month_filter=month_filter,
            period_filter=period_filter,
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


def _render_history_customer_table() -> None:
    try:
        history_display = build_customer_history_display(
            year_filter=year_filter,
            month_filter=month_filter,
            period_filter=period_filter,
        )
    except Exception as error:
        st.error(f"Could not load customer history: {error}")
        history_display = pd.DataFrame()

    if history_display.empty:
        st.info("No customer analytics for the selected filters.")
    else:
        ui.render_finance_dataframe(
            history_display,
            label_column="Name Customer",
            download_label="Download history customer (CSV)",
            download_file_name="history_customer.csv",
            download_key="finance_download_history_customer",
        )


def _render_history_customer_bl_table() -> None:
    try:
        history_display = build_customer_bl_history_display(
            year_filter=year_filter,
            month_filter=month_filter,
            period_filter=period_filter,
        )
    except Exception as error:
        st.error(f"Could not load BL & customer history: {error}")
        history_display = pd.DataFrame()

    if history_display.empty:
        st.info("No BL & customer analytics for the selected filters.")
    else:
        ui.render_finance_dataframe(
            history_display,
            label_column="Name Customer",
            download_label="Download history BL & customer (CSV)",
            download_file_name="history_customer_bl.csv",
            download_key="finance_download_history_customer_bl",
        )


def _show_financial_history_section() -> None:
    ui.section_title("FINANCIAL HISTORY")
    with st.expander("View financial history tables", expanded=False):
        with st.expander("HISTORY BUDGET", expanded=False):
            _render_history_budget_table()
        with st.expander("HISTORY CUSTOMER", expanded=False):
            _render_history_customer_table()
        with st.expander("HISTORY BL & CUSTOMER", expanded=False):
            _render_history_customer_bl_table()


def _show_post_analysis(
    validation: ServicesSummaryResult,
    *,
    period_label: str,
    year_sel: int,
    month_sel: int,
) -> None:
    _show_budget_compliance_section(
        year_sel=year_sel,
        month_sel=month_sel,
    )
    _show_detail_tables(validation, period_label=period_label)
    _show_file_quick_book(validation)


_show_updates_section()

st.markdown("---")

# --- Carga de archivos operativos ---
col_bj, col_ql, col_primus = st.columns(3)

with col_bj:
    file_blue_jay = st.file_uploader(
        "File Blue Jay Trucking",
        type=["csv", "xlsx", "xls"],
        help=FINANCE_FILE_HELP,
        key="finance_upload_blue_jay",
    )

with col_ql:
    file_quick = st.file_uploader(
        "File Quick Logistics",
        type=["csv", "xlsx", "xls"],
        help=FINANCE_FILE_HELP,
        key="finance_upload_quick_logistics",
    )

with col_primus:
    file_primus = st.file_uploader(
        "File Primus",
        type=["csv", "xlsx", "xls", "txt"],
        help=PRIMUS_FILE_HELP,
        key="finance_upload_primus",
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

if file_quick is not None:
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

if file_primus is not None:
    sig = _file_signature(file_primus)
    if st.session_state.get(_SIG_PRIMUS) != sig:
        primus_error = _parse_primus_upload(file_primus)
        if primus_error:
            st.error(f"Primus: {primus_error}")
            st.session_state.pop(_SIG_PRIMUS, None)
        else:
            st.session_state[_SIG_PRIMUS] = sig
            _clear_analysis_outputs()
            row_count = st.session_state.get("finance_primus_row_count", 0)
            st.success(f"Primus: **{row_count:,}** rows loaded.")

bj_ok = _SESSION_BJ in st.session_state
ql_ok = _SESSION_QL in st.session_state
primus_ok = _SESSION_PRIMUS_APROBADO in st.session_state
all_files_ready = bj_ok and ql_ok and primus_ok

st.caption(
    " · ".join(
        [
            f"{'✅' if bj_ok else '⬜'} Blue Jay",
            f"{'✅' if ql_ok else '⬜'} Quick Logistics",
            f"{'✅' if primus_ok else '⬜'} Primus",
        ]
    )
)

# --- Analysis ---
with st.expander("Summary rules (conditions)", expanded=False):
    st.markdown(
        f"""
        - **BUDGET:** tabla ``budget`` por **BL**, mes y año del análisis (columna antes de FACTURADO).
        - **FACTURADO (Quick Books):** suma de **Amount** por **Business Line**
          (**Warehouse Quick** → {BL_WH_QUICK}; **Warehouse Leasing** no se registra).
        - **QuickApp:** columnas APROBADO / FINALIZADO / EN EJECUCIÓN (tabla local, ETL 05:00).
        - **Primus:** {BL_LTL} en APROBADO NO FACTURADO y EN EJECUCIÓN.
        - **TOTAL ACUMULADO:** suma de FACTURADO + APROBADO + FINALIZADO + EN EJECUCIÓN por fila.
        - **% CUMPLIMIENTO:** TOTAL ACUMULADO / BUDGET por fila.
        - **PROMEDIO DIA:** TOTAL ACUMULADO / Cutoff Days del mes.
        """
    )

try:
    month_options = available_month_options()
except Exception as error:
    st.error(f"Could not read the services snapshot: {error}")
    st.stop()

if not month_options:
    st.warning("No months available in the snapshot. Run the services ETL.")
    st.stop()

labels = [label for _, _, label in month_options]
default_idx = 0
today = datetime.now()
for idx, (y, m, _) in enumerate(month_options):
    if y == today.year and m == today.month:
        default_idx = idx
        break

selected_label = st.selectbox(
    "Month",
    labels,
    index=default_idx,
    key="finance_services_month",
)
selected = next(item for item in month_options if item[2] == selected_label)
year_sel, month_sel = selected[0], selected[1]

run_analysis = st.button(
    "Analysis",
    type="primary",
    disabled=not all_files_ready,
    help="All three files must be loaded.",
    key="finance_run_analysis",
)

if run_analysis and all_files_ready:
    try:
        with st.spinner(
            "Consolidating registers, classifying Business Line, and building Budget Compliance…"
        ):
            consolidated = run_finance_analysis(
                st.session_state[_SESSION_BJ],
                st.session_state[_SESSION_QL],
            )
            enriched, customer_missing, customer_summary, customer_bl_summary = (
                enrich_consolidated_with_customers(
                    consolidated,
                    year=year_sel,
                    month=month_sel,
                )
            )
            try:
                inserted_qb = insert_new_quickbooks(enriched)
            except Exception as db_error:
                inserted_qb = 0
                st.warning(f"Could not save to quickbooks: {db_error}")
            else:
                st.session_state["finance_quickbooks_db_inserted"] = inserted_qb
                try:
                    refresh_quickbooks_analytics()
                except Exception as db_error:
                    st.warning(
                        f"QuickBooks saved; could not refresh quickbooks_analytics: {db_error}"
                    )
            primus_raw = st.session_state.get(_SESSION_PRIMUS_RAW)
            inserted_primus = 0
            if primus_raw is not None:
                try:
                    inserted_primus = insert_new_primus(primus_raw)
                except Exception as db_error:
                    st.warning(f"Could not save to primus: {db_error}")
            st.session_state["finance_primus_db_inserted_analysis"] = inserted_primus
            st.session_state[_SESSION_ANALYSIS] = enriched
            result = run_services_summary(
                year=year_sel,
                month=month_sel,
                primus_aprobado=st.session_state.get(_SESSION_PRIMUS_APROBADO),
                primus_en_ejecucion=st.session_state.get(_SESSION_PRIMUS_EJECUCION),
                primus_detail=st.session_state.get(_SESSION_PRIMUS_DETAIL),
                consolidated_register=enriched,
            )
            result.customer_missing = customer_missing
            result.customer_month_summary = customer_summary
            try:
                merge_analysis_month_into_customer_analytics(
                    year=year_sel,
                    month=month_sel,
                    file_summary=customer_summary,
                )
            except Exception as db_error:
                st.warning(
                    f"Analysis completed; could not update quickbooks_customer_analytics: {db_error}"
                )
            try:
                merge_analysis_month_into_customer_bl_analytics(
                    year=year_sel,
                    month=month_sel,
                    file_summary=customer_bl_summary,
                )
            except Exception as db_error:
                st.warning(
                    "Analysis completed; could not update "
                    f"quickbooks_customer_bl_analytics: {db_error}"
                )
            st.session_state[_SESSION_SERVICES_SUMMARY] = result.matrix
            st.session_state[_SESSION_SERVICES_VALIDATION] = result
            st.session_state[_SESSION_SERVICES_PERIOD] = selected_label
        st.success("Analysis completed.")
    except Exception as error:
        st.error(f"Could not complete the analysis: {error}")

if not all_files_ready:
    st.info("Load all **three files** and click **Analysis**.")
elif _SESSION_ANALYSIS not in st.session_state:
    st.info("Click **Analysis** to generate **BUDGET COMPLIANCE**.")
else:
    validation: ServicesSummaryResult | None = st.session_state.get(
        _SESSION_SERVICES_VALIDATION
    )
    period = st.session_state.get(_SESSION_SERVICES_PERIOD, selected_label)
    if validation is not None:
        st.markdown("---")
        _show_post_analysis(
            validation,
            period_label=period,
            year_sel=year_sel,
            month_sel=month_sel,
        )

st.markdown("---")
_show_financial_history_section()
