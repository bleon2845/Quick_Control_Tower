"""Autenticación obligatoria para despliegues públicos (formulario Streamlit + session state)."""

from __future__ import annotations

import os

import streamlit as st

from services.secrets_env import get_config_value

_SESSION_OK = "_qct_auth_ok"
_SESSION_USER = "_qct_auth_user"


def auth_disabled() -> bool:
    raw = get_config_value("QCT_AUTH_DISABLED") or os.getenv("QCT_AUTH_DISABLED", "")
    return str(raw).strip().lower() in ("1", "true", "yes")


def _parse_users_env(raw: str) -> dict[str, str]:
    users: dict[str, str] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part or ":" not in part:
            continue
        username, password = part.split(":", 1)
        users[username.strip()] = password.strip()
    return users


def load_credentials() -> dict[str, str]:
    """
    Usuario → contraseña en texto plano (almacenar solo en secret manager / env del servidor).

    Prioridad: ``QCT_AUTH_USERS`` (user:pass,user2:pass2) → ``QCT_AUTH_USERNAME`` + ``QCT_AUTH_PASSWORD``.
    También se leen desde ``secrets.toml`` con las mismas claves.
    """
    users_raw = get_config_value("QCT_AUTH_USERS")
    if users_raw:
        parsed = _parse_users_env(users_raw)
        if parsed:
            return parsed

    username = get_config_value("QCT_AUTH_USERNAME")
    password = get_config_value("QCT_AUTH_PASSWORD")
    if username and password:
        return {username.strip(): password.strip()}
    return {}


def require_login() -> None:
    """Bloquea la página hasta login válido. Llamar al inicio de cada ``pages/*.py`` y ``Home.py``."""
    if auth_disabled():
        return

    credentials = load_credentials()
    if not credentials:
        st.error(
            "La aplicación requiere autenticación pero no hay usuarios configurados. "
            "Defina `QCT_AUTH_USERNAME` y `QCT_AUTH_PASSWORD` (o `QCT_AUTH_USERS`) "
            "en el entorno del servidor. Ver **DEPLOY.md**."
        )
        st.stop()

    if st.session_state.get(_SESSION_OK):
        return

    st.markdown("### Inicio de sesión — Quick Control Tower")
    with st.form("qct_login_form", clear_on_submit=False):
        username = st.text_input("Usuario", autocomplete="username")
        password = st.text_input("Contraseña", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("Entrar", type="primary", use_container_width=True)

    if submitted:
        if credentials.get(username) == password:
            st.session_state[_SESSION_OK] = True
            st.session_state[_SESSION_USER] = username
            st.rerun()
        st.error("Usuario o contraseña incorrectos.")
    st.stop()


def render_logout_button() -> None:
    """Botón en sidebar; llamar tras ``render_sidebar_brand`` si aplica."""
    if auth_disabled() or not st.session_state.get(_SESSION_OK):
        return
    user = st.session_state.get(_SESSION_USER, "")
    if user:
        st.sidebar.caption(f"Sesión: **{user}**")
    if st.sidebar.button("Cerrar sesión", use_container_width=True):
        st.session_state.pop(_SESSION_OK, None)
        st.session_state.pop(_SESSION_USER, None)
        st.rerun()
