"""Punto de entrada: menú lateral ordenado y ejecución de la página seleccionada."""

import streamlit as st

from utils.app_navigation import build_app_navigation
from utils.auth import require_login
from utils.ui import apply_global_styles, render_sidebar_brand

st.set_page_config(
    page_title="Quick Control Tower",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
apply_global_styles()
render_sidebar_brand()

pg = build_app_navigation()
pg.run()
