"""Menú lateral con orden fijo vía ``st.navigation`` (Streamlit nativo)."""

from __future__ import annotations

import streamlit as st

from utils.auth import auth_disabled, is_client_user


def _all_pages() -> list[st.Page]:
    return [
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
            "screens/Containers.py",
            title="Containers",
            icon="📦",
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


def _client_pages() -> list[st.Page]:
    return [
        st.Page(
            "screens/Inbound_Client_KPIs.py",
            title="Inbound Client KPIs",
            icon="📥",
            default=True,
        ),
        st.Page(
            "screens/Outbound_Client_KPIs.py",
            title="Outbound Client KPIs",
            icon="📤",
        ),
    ]


def build_app_navigation() -> st.navigation:
    """Company users: menú completo. Client users: solo KPIs Inbound/Outbound."""
    if auth_disabled() or not is_client_user():
        pages = _all_pages()
    else:
        pages = _client_pages()
    return st.navigation(pages, position="sidebar")
