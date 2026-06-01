"""Menú lateral con orden fijo vía ``st.navigation`` (Streamlit nativo)."""

from __future__ import annotations

import streamlit as st


def build_app_navigation() -> st.navigation:
    """Orden: Home → Inbound → Outbound → Finances → Rates → Inventory → Commercial."""
    pages = [
        st.Page(
            "views/home_dashboard.py",
            title="Home",
            icon="🏠",
            default=True,
        ),
        st.Page(
            "screens/Inbound_Client_KPIs.py",
            title="Inbound Client KPIs",
            icon="📥",
        ),
        st.Page(
            "screens/Outbound_Client_KPIs.py",
            title="Outbound Client KPIs",
            icon="📤",
        ),
        st.Page(
            "screens/Finances.py",
            title="Finances",
            icon="💰",
        ),
        st.Page(
            "screens/Rates_EasyPost.py",
            title="Rates EasyPost",
            icon="📦",
        ),
        st.Page(
            "screens/Inventory.py",
            title="Inventory",
            icon="📋",
        ),
        st.Page(
            "screens/Commercial_KPIs.py",
            title="Commercial KPIs",
            icon="📊",
        ),
    ]
    return st.navigation(pages, position="sidebar")
