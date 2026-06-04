"""Textos de ayuda para medición de KPIs en dashboards Streamlit."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from services import asn_analysis
from services import columns as col
from services import out_analysis
import utils.ui as ui

OUTBOUND_LATE_TABLE_DATETIME_COLUMNS = [
    "ORDERDATE",
    "PICKINGFINISHTIME",
    "REQUIREDDESPATCHDATE",
    "DESPATCHDATE",
]

TOP_RECEIVED_PRODUCTS_CLIENTS = frozenset({"LANDERS", "SALONIN", "KERAMER"})


def render_data_load_success(message: str) -> None:
    """Banner verde de carga exitosa (mismo estilo que st.success)."""
    st.success(message)


def render_kpi_measurement_help(title: str, body: str) -> None:
    st.markdown(f"**{title}**")
    st.info(body)


def outbound_ontime_help(client_filter: str) -> tuple[str, str]:
    client = str(client_filter or "All").upper().strip()
    if client == "LANDERS":
        return (
            "How is the On-Time KPI calculated?",
            "For **LANDERS**, an order is **On Time** when picking finish (or despatch as fallback) "
            "meets the required dispatch date: before the required date, or on the required date "
            "before 18:00. Otherwise it is **Late**. Only **DESPATCHED** orders are measured.",
        )
    if client == "BENECASA":
        return (
            "How is the On-Time KPI calculated?",
            "For **BENECASA**, an order is **On Time** when creation-to-packed time is "
            "**2 business days or less** (TIMECREATIONUNTILPACKED). Only **DESPATCHED** orders are measured.",
        )
    return (
        "How is the On-Time KPI calculated?",
        "An order is **On Time** when picking finish is within **2 business days** from order creation "
        "(TIMECREATIONUNTILPACKED). Only **DESPATCHED** orders are measured.",
    )


def outbound_cutoff_help() -> tuple[str, str]:
    return (
        "How is the Cutoff On-Time KPI calculated?",
        "An order is **Late** for cutoff only when **ORDERDATE** is between **11:00 and 18:00** "
        "and **REQUIREDDESPATCHDATE** falls on the **same calendar day** as the order date. "
        "All other valid orders are **On Time** for cutoff. Only **DESPATCHED** orders are measured.",
    )


def inbound_ontime_help(client_filter: str) -> tuple[str, str]:
    client = str(client_filter or "All").upper().strip()
    client_line = f" for **{client}**" if client != "ALL" else ""
    return (
        "How is the On-Time KPI calculated?",
        f"Inbound On-Time{client_line} compares business days from estimated time to dock "
        "(or estimated delivery) to booked-in date: **NORMAL** ASNs must be within **2 business days**, "
        "**RETURN** ASNs within **7 business days**.",
    )


def render_outbound_measurement_panels(client_filter: str) -> None:
    if str(client_filter or "All").strip().upper() == "ALL":
        return
    title, body = outbound_ontime_help(client_filter)
    render_kpi_measurement_help(title, body)
    if str(client_filter).strip().upper() == "LANDERS":
        cutoff_title, cutoff_body = outbound_cutoff_help()
        render_kpi_measurement_help(cutoff_title, cutoff_body)


def render_inbound_measurement_panels(client_filter: str) -> None:
    if str(client_filter or "All").strip().upper() == "ALL":
        return
    title, body = inbound_ontime_help(client_filter)
    render_kpi_measurement_help(title, body)


def _format_outbound_late_table_datetime_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    view_df = df.copy()
    for datetime_col in columns:
        if datetime_col in view_df.columns:
            parsed_series = pd.to_datetime(view_df[datetime_col], errors="coerce")
            view_df[datetime_col] = parsed_series.dt.strftime("%m/%d/%Y %H:%M").fillna("")
    return view_df


def render_late_ontime_orders_table_section(df: pd.DataFrame) -> None:
    """Tabla de órdenes DESPATCHED LATE en ONTIME (mismos filtros que los KPI)."""
    late_df = out_analysis.build_late_ontime_orders_table(df)
    st.markdown("#### Late Orders (On-Time)")
    if late_df.empty:
        st.info("No late orders for the selected filters.")
        return

    display_df = _format_outbound_late_table_datetime_columns(
        late_df, OUTBOUND_LATE_TABLE_DATETIME_COLUMNS
    )
    st.caption(f"{len(display_df):,} order(s) late on On-Time KPI.")
    st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_late_cutoff_orders_table_section(df: pd.DataFrame) -> None:
    """Tabla de órdenes DESPATCHED LATE en CUTOFFTIMECOMPLIANCE."""
    late_df = out_analysis.build_late_cutoff_orders_table(df)
    st.markdown("#### Late Orders (Cutoff)")
    if late_df.empty:
        st.info("No late cutoff orders for the selected filters.")
        return

    display_df = _format_outbound_late_table_datetime_columns(late_df, ["ORDERDATE"])
    st.caption(f"{len(display_df):,} order(s) late on Cutoff KPI.")
    st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_late_asn_table_section(
    df: pd.DataFrame,
    *,
    type_filter: str | None,
    key_suffix: str,
    date_columns: list[str] | None = None,
) -> None:
    """Tabla de ASN en estado LATE bajo el gráfico on-time (respeta filtros del DataFrame)."""
    late_df = asn_analysis.build_late_asn_table(df, type_filter=type_filter)
    st.markdown("#### Late ASNs")
    if late_df.empty:
        st.info("No late ASNs for the selected filters.")
        return

    display_df = late_df.copy()
    if date_columns:
        display_df = col.format_datetime_columns(display_df, date_columns)

    st.caption(f"{len(display_df):,} ASN(s) with at least one late line.")
    st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_top_received_products_section(
    df: pd.DataFrame,
    *,
    client_filter: str,
    type_filter: str | None,
    key_suffix: str,
) -> None:
    """Ranking top 3 productos recibidos (LANDERS, SALONIN, KERAMER con imagen en datos)."""
    client = str(client_filter or "All").strip().upper()
    if client not in TOP_RECEIVED_PRODUCTS_CLIENTS:
        return
    if not asn_analysis.client_has_product_images(df):
        return

    ranked = asn_analysis.build_top_received_products_table(df, type_filter=type_filter)
    if ranked.empty:
        st.markdown("#### Top received products")
        st.info("No product image data for the selected filters.")
        return

    ui.render_product_ranking_cards(
        ranked,
        title="Top received products",
        subtitle="Top 3 SKUs by units received (current filters).",
    )


def render_detail_table_section(
    df_view,
    *,
    section_title: str,
    download_filename: str,
    session_key: str,
    download_key: str,
) -> None:
    """Tabla al final de la página: oculta por defecto, botón mostrar/ocultar + CSV."""
    if df_view is None or getattr(df_view, "empty", True):
        return

    st.markdown("---")
    ui_section = section_title
    st.subheader(ui_section)

    show_key = f"{session_key}_visible"
    if show_key not in st.session_state:
        st.session_state[show_key] = False

    btn_col, _ = st.columns([1, 3])
    with btn_col:
        label = "Hide detail table" if st.session_state[show_key] else "Show detail table"
        if st.button(label, key=f"{session_key}_toggle"):
            st.session_state[show_key] = not st.session_state[show_key]
            st.rerun()

    if st.session_state[show_key]:
        st.dataframe(df_view, use_container_width=True)
        st.download_button(
            label="Download detail (CSV)",
            data=df_view.to_csv(index=False).encode("utf-8-sig"),
            file_name=download_filename,
            mime="text/csv",
            key=download_key,
        )
