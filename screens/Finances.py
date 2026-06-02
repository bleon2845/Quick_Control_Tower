"""Finances: carga de archivos, Business Line y resumen de ingresos."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

import utils.ui as ui
from services.finance_business_line import run_finance_analysis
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
from services.finance_services_summary import (
    ServicesSummaryResult,
    available_month_options,
    build_bi_smart_contribution_summary,
    matrix_for_display,
    run_services_summary,
)
from utils.auth import require_login

st.set_page_config(
    page_title="Finances | Quick Control Tower",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
ui.apply_global_styles()

ui.page_header(
    title="Finances",
    subtitle=(
        "Cargue los archivos, pulse **Analysis** y revise **REVENUE**. "
        "Use **DETAIL TABLES** y **FILE QUICK BOOK** cuando necesite validar totales y detalle."
    ),
)

FINANCE_FILE_HELP = (
    "CSV o Excel (.xlsx, .xls). Encabezados: "
    + ", ".join(FINANCE_REGISTER_HEADERS)
    + ". Los datos suelen empezar dos filas debajo del encabezado."
)
PRIMUS_FILE_HELP = (
    "Primus: descarta fila 1, encabezados en fila 2. Usa BillTo Amount y Current Status."
)

_SESSION_BJ = "finance_df_blue_jay"
_SESSION_QL = "finance_df_quick_logistics"
_SESSION_PRIMUS_APROBADO = "finance_primus_aprobado"
_SESSION_PRIMUS_EJECUCION = "finance_primus_en_ejecucion"
_SESSION_PRIMUS_DETAIL = "finance_primus_detail"
_SESSION_ANALYSIS = "finance_analysis_df"
_SESSION_SERVICES_SUMMARY = "finance_services_summary_pivot"
_SESSION_SERVICES_PERIOD = "finance_services_summary_period"
_SESSION_SERVICES_VALIDATION = "finance_services_validation"

_SIG_BJ = "finance_sig_blue_jay"
_SIG_QL = "finance_sig_quick"
_SIG_PRIMUS = "finance_sig_primus"


def _file_signature(uploaded_file) -> str:
    return f"{uploaded_file.name}:{uploaded_file.size}"


def _parse_register_upload(uploaded_file) -> tuple[object, str | None]:
    try:
        with st.spinner(f"Leyendo {uploaded_file.name}…"):
            result = parse_finance_register(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
        return result, None
    except ValueError as error:
        return None, str(error)
    except Exception as error:
        return None, f"No se pudo procesar el archivo: {error}"


def _parse_primus_upload(uploaded_file) -> str | None:
    try:
        with st.spinner(f"Procesando {uploaded_file.name}…"):
            primus_df = parse_primus_file(
                uploaded_file.getvalue(),
                filename=uploaded_file.name or "",
            )
            aprobado, en_ejecucion = summarize_primus_for_income_matrix(primus_df)
            detail = build_primus_validation_detail(primus_df)
        st.session_state[_SESSION_PRIMUS_APROBADO] = aprobado
        st.session_state[_SESSION_PRIMUS_EJECUCION] = en_ejecucion
        st.session_state[_SESSION_PRIMUS_DETAIL] = detail
        return None
    except Exception as error:
        st.session_state.pop(_SESSION_PRIMUS_APROBADO, None)
        st.session_state.pop(_SESSION_PRIMUS_EJECUCION, None)
        st.session_state.pop(_SESSION_PRIMUS_DETAIL, None)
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
        _SIG_QL,
        _SIG_PRIMUS,
    ):
        st.session_state.pop(key, None)
    _clear_analysis_outputs()


def _clear_downstream_from_quick() -> None:
    for key in (
        _SESSION_PRIMUS_APROBADO,
        _SESSION_PRIMUS_EJECUCION,
        _SESSION_PRIMUS_DETAIL,
        _SIG_PRIMUS,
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


def _show_revenue_section(*, period_label: str, year_sel: int, month_sel: int) -> None:
    ui.section_title("REVENUE")
    st.caption(f"Período QuickApp (BI Smart): **{period_label}**")
    pivot = st.session_state[_SESSION_SERVICES_SUMMARY]
    display = matrix_for_display(pivot)
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.download_button(
        label="Descargar REVENUE (CSV)",
        data=display.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"revenue_summary_{year_sel}_{month_sel:02d}.csv",
        mime="text/csv",
        key="finance_download_services_summary",
    )


def _show_detail_tables(validation: ServicesSummaryResult, *, period_label: str) -> None:
    ui.section_title("DETAIL TABLES")
    with st.expander("Desplegar tablas de totales", expanded=False):
        st.markdown("##### Quick Books")
        st.caption("Totales del registro → columna **FACTURADO** en REVENUE.")
        reg_detail = validation.register_facturado_detail
        if reg_detail is None or reg_detail.empty:
            st.info("Sin totales de Quick Books.")
        else:
            st.dataframe(reg_detail, use_container_width=True, hide_index=True)

        st.markdown("##### QuickApp")
        st.caption(f"Base de datos — snapshot **{period_label}**.")
        bi_summary = build_bi_smart_contribution_summary(validation.bi_smart_used_in_matrix)
        if bi_summary.empty:
            st.info("Sin totales QuickApp para este mes.")
        else:
            st.dataframe(bi_summary, use_container_width=True, hide_index=True)

        st.markdown("##### Primus")
        st.caption("Totales → **INGRESO INTERSTATE LTL** (APROBADO / EN EJECUCIÓN).")
        primus_detail = validation.primus_detail
        if primus_detail is None or primus_detail.empty:
            st.info("Sin totales Primus.")
        else:
            primus_summary = build_primus_contribution_summary(primus_detail)
            st.dataframe(primus_summary, use_container_width=True, hide_index=True)


def _show_file_quick_book(validation: ServicesSummaryResult) -> None:
    consolidated = validation.consolidated_register
    primus_detail = validation.primus_detail

    ui.section_title("FILE QUICK BOOK")
    with st.expander("Desplegar archivos de detalle", expanded=False):
        st.markdown("##### Quick Books")
        st.caption(
            "Registro consolidado Blue Jay + Quick Logistics con **Entity** y **Business Line**."
        )
        if consolidated is None or consolidated.empty:
            st.info("Sin registro consolidado.")
        else:
            st.dataframe(
                _format_register_df(consolidated),
                use_container_width=True,
                hide_index=True,
            )
            st.download_button(
                label="Descargar Quick Books (CSV)",
                data=consolidated.to_csv(index=False).encode("utf-8-sig"),
                file_name="finance_quickbook_consolidated.csv",
                mime="text/csv",
                key="finance_download_quickbook",
            )

        st.markdown("##### Primus")
        st.caption(
            "Detalle del archivo con clasificación (**Fila resumen**, **Columna resumen**) "
            "antes de los totales en REVENUE."
        )
        if primus_detail is None or primus_detail.empty:
            st.info("Sin detalle Primus.")
        else:
            st.dataframe(primus_detail, use_container_width=True, hide_index=True)


def _show_post_analysis(
    validation: ServicesSummaryResult,
    *,
    period_label: str,
    year_sel: int,
    month_sel: int,
) -> None:
    _show_revenue_section(
        period_label=period_label,
        year_sel=year_sel,
        month_sel=month_sel,
    )
    _show_detail_tables(validation, period_label=period_label)
    _show_file_quick_book(validation)


# --- Carga de archivos (parte superior) ---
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
            st.success(f"Blue Jay: **{len(bj_result.dataframe):,}** filas.")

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
            st.success(f"Quick Logistics: **{len(ql_result.dataframe):,}** filas.")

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
            aprobado = st.session_state.get(_SESSION_PRIMUS_APROBADO, 0.0)
            en_ejec = st.session_state.get(_SESSION_PRIMUS_EJECUCION, 0.0)
            st.success(
                f"Primus — LTL aprobado **{aprobado:,.2f}**, "
                f"en ejecución **{en_ejec:,.2f}**."
            )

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
with st.expander("Documentación del resumen (condiciones)", expanded=False):
    st.markdown(
        """
        - **FACTURADO (Quick Books):** suma de **Amount** por **Business Line**
          (**Warehouse Quick** → INGRESO BODEGA QUICK; **Warehouse Leasing** no se registra).
        - **QuickApp:** columnas APROBADO / FINALIZADO / EN EJECUCIÓN (tabla local, ETL 05:00).
        - **Primus:** INTERSTATE LTL en APROBADO NO FACTURADO y EN EJECUCIÓN.
        - **TOTAL ACUMULADO** y **% CUMPLIMIENTO** sin reglas automáticas.
        """
    )

try:
    month_options = available_month_options()
except Exception as error:
    st.error(f"No se pudo leer el snapshot de servicios: {error}")
    st.stop()

if not month_options:
    st.warning("No hay meses disponibles en el snapshot. Ejecute el ETL de servicios.")
    st.stop()

labels = [label for _, _, label in month_options]
default_idx = 0
today = datetime.now()
for idx, (y, m, _) in enumerate(month_options):
    if y == today.year and m == today.month:
        default_idx = idx
        break

selected_label = st.selectbox(
    "Mes (QuickApp)",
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
    help="Requiere los tres archivos cargados.",
    key="finance_run_analysis",
)

if run_analysis and all_files_ready:
    try:
        with st.spinner(
            "Consolidando registro, clasificando Business Line y generando REVENUE…"
        ):
            consolidated = run_finance_analysis(
                st.session_state[_SESSION_BJ],
                st.session_state[_SESSION_QL],
            )
            st.session_state[_SESSION_ANALYSIS] = consolidated
            result = run_services_summary(
                year=year_sel,
                month=month_sel,
                primus_aprobado=st.session_state.get(_SESSION_PRIMUS_APROBADO),
                primus_en_ejecucion=st.session_state.get(_SESSION_PRIMUS_EJECUCION),
                primus_detail=st.session_state.get(_SESSION_PRIMUS_DETAIL),
                consolidated_register=consolidated,
            )
            st.session_state[_SESSION_SERVICES_SUMMARY] = result.matrix
            st.session_state[_SESSION_SERVICES_VALIDATION] = result
            st.session_state[_SESSION_SERVICES_PERIOD] = selected_label
    except Exception as error:
        st.error(f"No se pudo completar el análisis: {error}")

if not all_files_ready:
    st.info("Cargue los **tres archivos** y pulse **Analysis**.")
elif _SESSION_ANALYSIS not in st.session_state:
    st.info("Pulse **Analysis** para generar **REVENUE**.")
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
