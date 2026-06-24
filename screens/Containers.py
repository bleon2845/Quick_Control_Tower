"""ASN pendientes con medidas de cartón y cálculo de pallets (ETL)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from services.container_pallet_validation import format_pallet_sizes_display
from services.etl.mintsoft_container_analytics_transform import (
    get_container_client_options,
    get_container_refresh_token,
    load_container_analysis_dataframe,
)
from utils.auth import require_company_user, require_login
import utils.ui as ui

DISPLAY_COLUMNS: tuple[tuple[str, str], ...] = (
    ("client_short_name", "Client"),
    ("asn_id", "ASN"),
    ("po_reference", "PO"),
    ("asn_status_name", "Status"),
    ("item_sku", "SKU"),
    ("item_name", "Product"),
    ("item_quantityexpected", "Qty expected"),
    ("pallet_sizes_display", "Pallet sizes"),
    ("units_per_pallet", "Units / pallet"),
    ("carton_quantity", "Units / carton"),
    ("calc_total_cartons", "Total cartons"),
    ("calc_mono_pallets", "Mono pallets (SKU)"),
    ("calc_cartons_per_mono_pallet", "Cartons / mono pallet"),
    ("calc_remainder_units", "Remainder units"),
    ("calc_remainder_cartons", "Remainder cartons"),
    ("asn_mono_pallets_total", "ASN mono pallets"),
    ("asn_multi_pallets", "ASN multi pallets"),
    ("carton_height", "H (cm)"),
    ("carton_width", "W (cm)"),
    ("carton_depth", "D (cm)"),
    ("estimated_delivery", "ETA"),
)

st.set_page_config(
    page_title="Containers | Quick Control Tower",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
require_company_user()
ui.apply_global_styles()

ui.page_header(
    title="Containers",
    subtitle=(
        "ASN lines not yet BOOKED IN with carton, pallet sizes, and pre-calculated "
        "mono/multi pallet counts (refreshed on each ETL sync)."
    ),
)


@st.cache_data(show_spinner=False, ttl=300)
def _cached_refresh_token() -> str:
    return get_container_refresh_token()


@st.cache_data(show_spinner="Loading container analysis from PostgreSQL…")
def _load_data(refresh_token: str) -> pd.DataFrame:
    df = load_container_analysis_dataframe()
    if df is None or df.empty:
        return df
    df = df.copy()
    if "pallet_sizes" in df.columns:
        df["pallet_sizes_display"] = df["pallet_sizes"].map(format_pallet_sizes_display)
    else:
        df["pallet_sizes_display"] = "—"
    return df


@st.cache_data(show_spinner=False, ttl=300)
def _cached_client_options(refresh_token: str) -> list[str]:
    return get_container_client_options()


def _apply_search(df: pd.DataFrame, query: str) -> pd.DataFrame:
    text = query.strip().lower()
    if not text or df.empty:
        return df
    client_match = df["client_short_name"].astype(str).str.lower().str.contains(
        text, na=False, regex=False
    )
    asn_match = df["asn_id"].astype(str).str.contains(text, na=False, regex=False)
    po_match = df["po_reference"].astype(str).str.lower().str.contains(
        text, na=False, regex=False
    )
    return df[client_match | asn_match | po_match]


refresh_token = _cached_refresh_token()
client_options = _cached_client_options(refresh_token)

st.sidebar.markdown("### Filters")
client_filter = st.sidebar.selectbox("Client", client_options, index=0)
status_filter = st.sidebar.selectbox(
    "Carton data",
    ["All", "With carton measures", "Missing carton measures"],
    index=0,
)
search_query = st.sidebar.text_input(
    "Search (Client, ASN, PO)",
    placeholder="e.g. ACME, 12345, PO-2024",
)

df = _load_data(refresh_token)

if df is None or df.empty:
    st.info(
        "No data in **mintsoft_analysis_container**. Run:\n\n"
        "`python -m services.etl.sync_mintsoft_product_cartons`\n\n"
        "or refresh analysis only:\n\n"
        "`python -m services.etl.mintsoft_container_analytics_transform`"
    )
    st.stop()

filtered = df.copy()

if client_filter != "All":
    filtered = filtered[
        filtered["client_short_name"].astype(str).str.strip().str.upper()
        == client_filter.strip().upper()
    ]

if status_filter == "With carton measures":
    filtered = filtered[filtered["carton_id"].notna()]
elif status_filter == "Missing carton measures":
    filtered = filtered[filtered["carton_id"].isna()]

filtered = _apply_search(filtered, search_query)

total_rows = len(filtered)
with_carton = int(filtered["carton_id"].notna().sum()) if total_rows else 0
missing_carton = total_rows - with_carton
with_calc = (
    int(filtered["calc_mono_pallets"].notna().sum())
    if total_rows and "calc_mono_pallets" in filtered.columns
    else 0
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("ASN lines (not BOOKED IN)", total_rows)
c2.metric("With carton measures", with_carton)
c3.metric("Missing carton measures", missing_carton)
c4.metric("Lines with pallet calc", with_calc)

if filtered.empty:
    st.warning("No rows match the selected filters.")
    st.stop()

table_cols = [col for col, _ in DISPLAY_COLUMNS if col in filtered.columns]
display_df = filtered[table_cols].copy()
display_df.columns = [
    label for col, label in DISPLAY_COLUMNS if col in filtered.columns
]

for src_col, label in DISPLAY_COLUMNS:
    if src_col == "estimated_delivery" and src_col in filtered.columns:
        display_df[label] = (
            pd.to_datetime(filtered[src_col], errors="coerce")
            .dt.strftime("%Y-%m-%d %H:%M")
            .fillna("—")
        )

st.markdown("### ASN lines")
st.dataframe(
    display_df,
    use_container_width=True,
    hide_index=True,
    height=min(600, 48 + 35 * max(len(display_df), 1)),
)

st.caption(
    f"Source: mintsoft_analysis_container · refreshed "
    f"{pd.to_datetime(filtered['refreshed_at'].max(), errors='coerce')}. "
    "Pallet counts are calculated during ETL (product cartons sync and ASN refresh)."
)
