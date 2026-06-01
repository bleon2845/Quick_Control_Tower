"""Finances: dos registros contables, consolidación y Business Line."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import utils.ui as ui
from services.finance_business_line import run_finance_analysis
from services.finance_register_parser import (
    FINANCE_REGISTER_HEADERS,
    parse_finance_register,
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
        "Cargue los registros de **Blue Jay Trucking** y **Quick Logistics**. "
        "Cada archivo se lee detectando encabezados y filas por la columna **Date**. "
        "Pulse **Analysis** para consolidar y clasificar **Business Line**."
    ),
)

FINANCE_FILE_HELP = (
    "CSV o Excel (.xlsx, .xls). Encabezados: "
    + ", ".join(FINANCE_REGISTER_HEADERS)
    + ". Los datos suelen empezar dos filas debajo del encabezado."
)

_SESSION_BJ = "finance_df_blue_jay"
_SESSION_QL = "finance_df_quick_logistics"
_SESSION_ANALYSIS = "finance_analysis_df"


def _parse_upload(uploaded_file) -> tuple[object, str | None]:
    if uploaded_file is None:
        return None, None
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


def _file_status_card(label: str, row_count: int | None, error: str | None) -> None:
    if error:
        st.error(error)
    elif row_count is not None:
        st.success(f"{label}: **{row_count:,}** transacciones listas.")
    else:
        st.info(f"{label}: pendiente de carga.")


col_bj, col_ql = st.columns(2)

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

bj_result, bj_error = _parse_upload(file_blue_jay)
ql_result, ql_error = _parse_upload(file_quick)

if bj_result is not None:
    st.session_state[_SESSION_BJ] = bj_result.dataframe
    st.session_state.pop(_SESSION_ANALYSIS, None)
elif file_blue_jay is None:
    st.session_state.pop(_SESSION_BJ, None)
    st.session_state.pop(_SESSION_ANALYSIS, None)
elif bj_error:
    st.session_state.pop(_SESSION_BJ, None)
    st.session_state.pop(_SESSION_ANALYSIS, None)

if ql_result is not None:
    st.session_state[_SESSION_QL] = ql_result.dataframe
    st.session_state.pop(_SESSION_ANALYSIS, None)
elif file_quick is None:
    st.session_state.pop(_SESSION_QL, None)
    st.session_state.pop(_SESSION_ANALYSIS, None)
elif ql_error:
    st.session_state.pop(_SESSION_QL, None)
    st.session_state.pop(_SESSION_ANALYSIS, None)

st.markdown("---")
c1, c2 = st.columns(2)
with c1:
    _file_status_card(
        "Blue Jay Trucking",
        len(st.session_state[_SESSION_BJ]) if _SESSION_BJ in st.session_state else None,
        bj_error,
    )
with c2:
    _file_status_card(
        "Quick Logistics",
        len(st.session_state[_SESSION_QL]) if _SESSION_QL in st.session_state else None,
        ql_error,
    )

both_loaded = _SESSION_BJ in st.session_state and _SESSION_QL in st.session_state

st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
run_analysis = st.button(
    "Analysis",
    type="primary",
    disabled=not both_loaded,
    help="Consolida ambos archivos y asigna Business Line.",
)

if run_analysis and both_loaded:
    with st.spinner("Consolidando y clasificando Business Line…"):
        st.session_state[_SESSION_ANALYSIS] = run_finance_analysis(
            st.session_state[_SESSION_BJ],
            st.session_state[_SESSION_QL],
        )

if not both_loaded:
    with st.expander("Columnas esperadas"):
        st.markdown(", ".join(f"**{h}**" for h in FINANCE_REGISTER_HEADERS))
    st.stop()

if _SESSION_ANALYSIS not in st.session_state:
    st.info("Ambos archivos están cargados. Pulse **Analysis** para ver el resultado consolidado.")
    st.stop()

df = st.session_state[_SESSION_ANALYSIS]

display_df = df.copy()
display_df["Date"] = pd.to_datetime(display_df["Date"], errors="coerce").dt.strftime(
    "%Y-%m-%d"
)
st.dataframe(display_df, use_container_width=True, hide_index=True)

st.download_button(
    label="Descargar análisis (CSV)",
    data=df.to_csv(index=False).encode("utf-8-sig"),
    file_name="finance_consolidated_analysis.csv",
    mime="text/csv",
    type="primary",
)
