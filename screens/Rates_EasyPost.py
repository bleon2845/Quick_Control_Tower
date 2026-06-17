"""Rates EasyPost: base maestra, cotización inmediata y descargas semanales."""

from __future__ import annotations

import streamlit as st

from utils.auth import require_company_user, require_login, render_logout_button
import utils.ui as ui

st.set_page_config(
    page_title="Rates EasyPost | Quick Control Tower",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)
require_login()
require_company_user()
ui.apply_global_styles()
render_logout_button()

from services.constants.easypost_constants import RUN_TYPE_IMMEDIATE, RUN_TYPE_WEEKLY
from services.easypost_rates_service import (
    count_master_rates,
    dataframe_to_excel_bytes,
    empty_template_dataframe,
    format_run_label,
    list_quote_runs,
    load_quotes_for_run,
    persist_quote_run,
    quote_dataframe,
    quotes_to_export_dataframe,
    read_rates_file,
    replace_master_rates,
    run_weekly_master_quotes,
    validate_fedex_account,
)
ui.page_header(
    title="Rates EasyPost",
    subtitle=(
        "Base maestra en PostgreSQL (easypost_rates). "
        "Cotización semanal automática los domingos a las 00:00."
    ),
)

MODE_IMMEDIATE = "Cotización inmediata"
MODE_MASTER = "Actualizar base maestra (programación semanal)"

try:
    master_count = count_master_rates()
except Exception as error:
    st.error(f"No se pudo conectar a la base de datos: {error}")
    st.stop()

# --- Plantilla vacía -----------------------------------------------------------
st.subheader("Plantilla de archivo")
st.write(
    "Descargue la estructura con las columnas requeridas, complétela y súbala "
    "según el modo de operación."
)
template_bytes = dataframe_to_excel_bytes(
    empty_template_dataframe(),
    sheet_name="Plantilla",
)
st.download_button(
    label="Descargar plantilla (solo columnas)",
    data=template_bytes,
    file_name="easypost_rates_plantilla.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    type="primary",
)

st.divider()

# --- Sidebar -------------------------------------------------------------------
with st.sidebar:
    st.metric("Filas en base maestra", f"{master_count:,}")
    selected_carrier = st.selectbox(
        "Transportadora (cotizaciones)",
        ["Todos", "FedEx"],
    )
    carrier_filter = "FedEx" if selected_carrier == "FedEx" else "Todos"

    with st.expander("Validación FedEx", expanded=False):
        if st.button("Validar carrier FedEx"):
            with st.spinner("Consultando EasyPost..."):
                try:
                    validation = validate_fedex_account()
                except Exception as exc:
                    st.error(str(exc))
                else:
                    if validation["status"] == "FOUND":
                        st.success("Carrier FedEx encontrado.")
                    else:
                        st.error("Carrier FedEx no encontrado.")

    with st.expander("Cotización semanal manual", expanded=False):
        st.caption(
            "Usa la base maestra actual y guarda resultados como una corrida "
            f"tipo `{RUN_TYPE_WEEKLY}`."
        )
        if st.button("Ejecutar cotización semanal ahora"):
            progress = st.progress(0.0)
            status = st.empty()

            def _progress(done: int, total: int) -> None:
                progress.progress(done / total if total else 0.0)
                status.text(f"Cotizando {done} de {total}...")

            with st.spinner("Cotizando base maestra..."):
                try:
                    result = run_weekly_master_quotes(
                        carrier_filter=carrier_filter,
                        progress=_progress,
                    )
                except Exception as exc:
                    st.error(str(exc))
                else:
                    st.success(
                        f"Corrida #{result['run_id']}: "
                        f"{result['input_row_count']:,} entradas, "
                        f"{result['quote_row_count']:,} filas de tarifa."
                    )
                    st.rerun()

operation_mode = st.radio(
    "¿Qué desea hacer?",
    [MODE_IMMEDIATE, MODE_MASTER],
    horizontal=True,
    help=(
        "**Cotización inmediata:** cotiza el archivo subido y guarda el resultado.\n\n"
        "**Actualizar base maestra:** reemplaza `easypost_rates`; el scheduler "
        "cotiza esa base cada domingo a las 00:00."
    ),
)

uploaded_file = st.file_uploader(
    "Archivo Excel o CSV",
    type=["xlsx", "xls", "csv"],
    help="Debe incluir exactamente las columnas de la plantilla.",
)

if uploaded_file:
    try:
        preview_df = read_rates_file(uploaded_file)
    except Exception as exc:
        st.error(f"Archivo inválido: {exc}")
        st.stop()

    st.subheader("Vista previa")
    st.dataframe(preview_df.head(10), use_container_width=True)
    st.write(f"Registros en archivo: **{len(preview_df):,}**")

    if operation_mode == MODE_MASTER:
        st.warning(
            "Esta acción **reemplaza por completo** la base maestra en PostgreSQL. "
            "Las cotizaciones semanales futuras usarán estos datos."
        )
        if st.button("Actualizar base maestra", type="primary"):
            progress_bar = st.progress(0.0)
            status_text = st.empty()

            def _save_progress(done: int, total: int) -> None:
                if total <= 0:
                    return
                progress_bar.progress(min(done / total, 1.0))
                if done == 0:
                    status_text.text("Preparando base de datos (desvincular cotizaciones y borrar maestra)…")
                else:
                    status_text.text(f"Insertando filas: {done:,} de {total:,}")

            try:
                rows = replace_master_rates(preview_df, progress=_save_progress)
            except Exception as exc:
                st.error(f"No se pudo guardar la base maestra: {exc}")
            else:
                progress_bar.progress(1.0)
                status_text.empty()
                st.success(f"Base maestra actualizada: {rows:,} filas.")
                st.rerun()

    else:
        if st.button("Ejecutar cotización inmediata", type="primary"):
            progress_bar = st.progress(0.0)
            status_text = st.empty()

            def _progress(done: int, total: int) -> None:
                progress_bar.progress(done / total if total else 0.0)
                status_text.text(f"Procesando {done} de {total}...")

            with st.spinner("Consultando tarifas EasyPost..."):
                records = quote_dataframe(
                    preview_df,
                    carrier_filter=carrier_filter,
                    progress=_progress,
                )
                run_id = persist_quote_run(
                    records,
                    run_type=RUN_TYPE_IMMEDIATE,
                    carrier_filter=carrier_filter,
                    input_row_count=len(preview_df),
                )

            rates_df = quotes_to_export_dataframe(records)
            st.subheader("Resultado")
            st.dataframe(rates_df, use_container_width=True)
            st.download_button(
                label="Descargar resultado",
                data=dataframe_to_excel_bytes(rates_df, sheet_name="Cotizacion"),
                file_name="easypost_cotizacion_inmediata.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            st.info(f"Resultado guardado en base de datos (corrida #{run_id}).")

st.divider()
st.subheader("Descargar cotizaciones guardadas")

runs_df = list_quote_runs(limit=100)
if runs_df.empty:
    st.info("Aún no hay cotizaciones guardadas en la base de datos.")
else:
    run_labels = {format_run_label(row): int(row["id"]) for _, row in runs_df.iterrows()}
    selected_label = st.selectbox("Seleccione una corrida", list(run_labels.keys()))
    run_id = run_labels[selected_label]
    quotes_df = load_quotes_for_run(run_id)
    if quotes_df.empty:
        st.warning("La corrida no tiene filas de cotización.")
    else:
        st.dataframe(quotes_df.head(20), use_container_width=True)
        st.download_button(
            label="Descargar cotización (Excel)",
            data=dataframe_to_excel_bytes(quotes_df, sheet_name="Cotizacion"),
            file_name=f"easypost_cotizacion_run_{run_id}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
