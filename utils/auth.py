"""Autenticación con 2FA por email, roles company/client y bloqueo por intentos fallidos."""

from __future__ import annotations

import html as html_module
import os
from contextlib import contextmanager

import streamlit as st

from services.secrets_env import get_config_value, get_database_url

_SESSION_OK = "_qct_auth_ok"
_SESSION_USER = "_qct_auth_user"
_SESSION_USER_ID = "_qct_auth_user_id"
_SESSION_USER_TYPE = "_qct_auth_user_type"
_SESSION_CLIENT = "_qct_auth_client"
_SESSION_PENDING_USER_ID = "_qct_auth_pending_user_id"
_SESSION_PENDING_PURPOSE = "_qct_auth_pending_purpose"
_SESSION_LOGIN_VIEW = "_qct_auth_login_view"
_SESSION_DEV_CODE = "_qct_auth_dev_code"

_LOGIN_VIEW_SIGN_IN = "sign_in"
_LOGIN_VIEW_RECOVER = "recover"
_LOGIN_VIEW_VERIFY = "verify"
_LOGIN_VIEW_RESET = "reset"


def auth_disabled() -> bool:
    raw = get_config_value("QCT_AUTH_DISABLED") or os.getenv("QCT_AUTH_DISABLED", "")
    return str(raw).strip().lower() in ("1", "true", "yes")


def auth_mode() -> str:
    """``env`` = credenciales en variables; ``database`` = usuarios PostgreSQL + 2FA."""
    explicit = (get_config_value("QCT_AUTH_MODE") or "").strip().lower()
    if explicit in ("env", "database"):
        return explicit
    if get_database_url():
        return "database"
    return "env"


def auth_dev_show_code() -> bool:
    """Muestra el código 2FA en pantalla cuando SMTP no está disponible (solo pruebas locales)."""
    raw = get_config_value("QCT_AUTH_DEV_SHOW_CODE") or os.getenv("QCT_AUTH_DEV_SHOW_CODE", "")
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


def _clear_auth_session() -> None:
    for key in (
        _SESSION_OK,
        _SESSION_USER,
        _SESSION_USER_ID,
        _SESSION_USER_TYPE,
        _SESSION_CLIENT,
        _SESSION_PENDING_USER_ID,
        _SESSION_PENDING_PURPOSE,
        _SESSION_LOGIN_VIEW,
        _SESSION_DEV_CODE,
    ):
        st.session_state.pop(key, None)


def _complete_login(*, user_id: int, email: str, user_type: str, client_shortname: str | None) -> None:
    st.session_state[_SESSION_OK] = True
    st.session_state[_SESSION_USER] = email
    st.session_state[_SESSION_USER_ID] = user_id
    st.session_state[_SESSION_USER_TYPE] = user_type
    st.session_state[_SESSION_CLIENT] = client_shortname
    st.session_state.pop(_SESSION_PENDING_USER_ID, None)
    st.session_state.pop(_SESSION_PENDING_PURPOSE, None)
    st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN


def get_current_user_email() -> str | None:
    if auth_disabled():
        return None
    return st.session_state.get(_SESSION_USER)


def get_user_type() -> str | None:
    if auth_disabled():
        return "company"
    return st.session_state.get(_SESSION_USER_TYPE)


def is_company_user() -> bool:
    return get_user_type() == "company"


def is_client_user() -> bool:
    return get_user_type() == "client"


def get_assigned_client() -> str | None:
    if auth_disabled():
        return None
    client = st.session_state.get(_SESSION_CLIENT)
    if client:
        return str(client).strip().upper()
    return None


def resolve_client_filter_options(all_options: list[str]) -> list[str]:
    """Restringe el selector de cliente para usuarios tipo client."""
    if auth_disabled() or is_company_user():
        return all_options
    assigned = get_assigned_client()
    if assigned:
        return [assigned]
    return all_options


def enforce_client_filter(selected: str) -> str:
    if auth_disabled() or is_company_user():
        return selected
    assigned = get_assigned_client()
    return assigned or selected


def client_user_restricted_data_source() -> bool:
    """Usuarios client solo pueden usar PostgreSQL (no API Mintsoft)."""
    return not auth_disabled() and is_client_user()


def _render_login_styles() -> None:
    st.markdown(
        """
        <style>
        section.main .block-container {
            padding-top: 2.5rem;
            max-width: 880px;
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #151515 !important;
            border: 1px solid rgba(253, 212, 2, 0.28) !important;
            border-top: 3px solid #FDD402 !important;
            border-radius: 10px !important;
            padding: 1.1rem 1.35rem 1.35rem 1.35rem !important;
        }
        .qct-login-title {
            color: #FDD402;
            font-size: 1.35rem;
            font-weight: 700;
            margin: 0.65rem 0 0.35rem 0;
        }
        .qct-login-subtitle {
            color: #D9D9D9;
            font-size: 0.9rem;
            margin-bottom: 1rem;
            line-height: 1.45;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@contextmanager
def _login_card(title: str, subtitle: str):
    """Tarjeta centrada: título y contenido con el mismo ancho."""
    _render_login_styles()
    _left, center, _right = st.columns([1, 1.35, 1])
    with center:
        with st.container(border=True):
            safe_title = html_module.escape(title)
            safe_subtitle = html_module.escape(subtitle)
            st.markdown(
                f"""
                <div class="qct-login-title">{safe_title}</div>
                <div class="qct-login-subtitle">{safe_subtitle}</div>
                """,
                unsafe_allow_html=True,
            )
            yield


def _require_env_login() -> None:
    credentials = load_credentials()
    if not credentials:
        st.error(
            "La aplicación requiere autenticación pero no hay usuarios configurados. "
            "Defina `QCT_AUTH_USERNAME` y `QCT_AUTH_PASSWORD` (o `QCT_AUTH_USERS`) "
            "en el entorno del servidor. Ver **DEPLOY.md**."
        )
        st.stop()

    with _login_card(
        "Inicio de sesión",
        "Quick Control Tower — acceso corporativo",
    ):
        with st.form("qct_login_form", clear_on_submit=False):
            username = st.text_input("Usuario", autocomplete="username")
            password = st.text_input("Contraseña", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Entrar", type="primary", use_container_width=True)

        if submitted:
            if credentials.get(username) == password:
                st.session_state[_SESSION_OK] = True
                st.session_state[_SESSION_USER] = username
                st.session_state[_SESSION_USER_TYPE] = "company"
                st.rerun()
            st.error("Usuario o contraseña incorrectos.")
    st.stop()


def _start_pending_verification(*, user_id: int, purpose: str) -> None:
    st.session_state[_SESSION_PENDING_USER_ID] = user_id
    st.session_state[_SESSION_PENDING_PURPOSE] = purpose
    st.session_state[_SESSION_LOGIN_VIEW] = (
        _LOGIN_VIEW_VERIFY if purpose == "login_2fa" else _LOGIN_VIEW_RESET
    )


def _deliver_auth_code(
    *,
    to_addr: str,
    code: str,
    purpose: str,
) -> tuple[bool, str | None]:
    """Envía el código por email o lo guarda en sesión (modo prueba)."""
    from services.auth_email import (
        email_configured,
        send_auth_code_email,
        send_password_reset_code_email,
    )

    if email_configured():
        try:
            if purpose == "login_2fa":
                send_auth_code_email(to_addr=to_addr, code=code)
            else:
                send_password_reset_code_email(to_addr=to_addr, code=code)
        except Exception as exc:
            return False, str(exc)
        return True, None

    if auth_dev_show_code():
        st.session_state[_SESSION_DEV_CODE] = code
        return True, None

    return False, (
        "SMTP no configurado. Defina SMTP_HOST (y credenciales) o active "
        "QCT_AUTH_DEV_SHOW_CODE=true para pruebas locales."
    )


def _handle_database_sign_in(email: str, password: str) -> None:
    from services.app_auth_store import authenticate_password, issue_auth_code, reset_failed_login_attempts
    from services.auth_email import email_configured

    user, error = authenticate_password(email, password)
    if error:
        st.error(error)
        return
    assert user is not None

    code = issue_auth_code(user.id, purpose="login_2fa")
    sent, send_error = _deliver_auth_code(
        to_addr=user.email,
        code=code,
        purpose="login_2fa",
    )
    if not sent:
        st.error(send_error or "No se pudo enviar el código de verificación.")
        return

    reset_failed_login_attempts(user.id)
    _start_pending_verification(user_id=user.id, purpose="login_2fa")
    if email_configured():
        st.info(f"Se envió un código de verificación a **{user.email}**.")
    else:
        st.warning(
            "Modo prueba activo (QCT_AUTH_DEV_SHOW_CODE). "
            "El código de verificación aparece en la siguiente pantalla."
        )
    st.rerun()


def _handle_database_verify_code(code: str) -> None:
    from services.app_auth_store import (
        find_user_by_id,
        record_successful_login,
        verify_auth_code,
    )

    user_id = st.session_state.get(_SESSION_PENDING_USER_ID)
    purpose = st.session_state.get(_SESSION_PENDING_PURPOSE)
    if not user_id or purpose != "login_2fa":
        st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
        st.rerun()

    ok, error = verify_auth_code(int(user_id), code, purpose="login_2fa")
    if not ok:
        st.error(error or "Código incorrecto.")
        return

    user = find_user_by_id(int(user_id))
    if user is None:
        st.error("Usuario no encontrado.")
        _clear_auth_session()
        st.rerun()

    record_successful_login(user.id)
    st.session_state.pop(_SESSION_DEV_CODE, None)
    _complete_login(
        user_id=user.id,
        email=user.email,
        user_type=user.user_type,
        client_shortname=user.client_shortname,
    )
    st.rerun()


def _handle_password_recovery_request(email: str) -> None:
    from services.app_auth_store import find_user_by_email, issue_auth_code
    from services.auth_email import email_configured

    user = find_user_by_email(email)
    if user is None or not user.is_active:
        st.info(
            "Si el correo está registrado, recibirá un código de recuperación en unos minutos."
        )
        st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
        st.rerun()
        return

    code = issue_auth_code(user.id, purpose="password_reset")
    sent, send_error = _deliver_auth_code(
        to_addr=user.email,
        code=code,
        purpose="password_reset",
    )
    if not sent:
        st.error(send_error or "No se pudo enviar el código.")
        return

    _start_pending_verification(user_id=user.id, purpose="password_reset")
    if email_configured():
        st.info(f"Se envió un código de recuperación a **{user.email}**.")
    else:
        st.warning(
            "Modo prueba activo. El código de recuperación aparece en la siguiente pantalla."
        )
    st.rerun()


def _handle_password_reset(code: str, new_password: str, confirm_password: str) -> None:
    from services.app_auth_store import update_password, verify_auth_code

    user_id = st.session_state.get(_SESSION_PENDING_USER_ID)
    purpose = st.session_state.get(_SESSION_PENDING_PURPOSE)
    if not user_id or purpose != "password_reset":
        st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
        st.rerun()

    if len(new_password) < 8:
        st.error("La nueva contraseña debe tener al menos 8 caracteres.")
        return
    if new_password != confirm_password:
        st.error("Las contraseñas no coinciden.")
        return

    ok, error = verify_auth_code(int(user_id), code, purpose="password_reset")
    if not ok:
        st.error(error or "Código incorrecto.")
        return

    try:
        update_password(int(user_id), new_password)
    except Exception as exc:
        st.error(f"No se pudo actualizar la contraseña: {exc}")
        return

    st.session_state.pop(_SESSION_PENDING_USER_ID, None)
    st.session_state.pop(_SESSION_PENDING_PURPOSE, None)
    st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
    st.success("Contraseña actualizada. Inicie sesión con su nueva contraseña.")
    st.rerun()


def _require_database_login() -> None:
    from services.app_auth_store import ensure_app_auth_schema
    from services.auth_email import email_configured
    from services.database import engine

    try:
        import utils.ui as ui

        ui.apply_global_styles()
    except Exception:
        pass

    try:
        ensure_app_auth_schema(engine)
    except Exception as exc:
        st.error(f"No se pudo inicializar el esquema de autenticación: {exc}")
        st.stop()

    view = st.session_state.get(_SESSION_LOGIN_VIEW, _LOGIN_VIEW_SIGN_IN)

    if view == _LOGIN_VIEW_VERIFY:
        with _login_card(
            "Verificación en dos pasos",
            "Ingrese el código de 6 dígitos enviado a su correo",
        ):
            dev_code = st.session_state.get(_SESSION_DEV_CODE)
            if auth_dev_show_code() and dev_code and not email_configured():
                st.warning(f"**Modo prueba** — código de verificación: `{dev_code}`")
            with st.form("qct_verify_form", clear_on_submit=True):
                code = st.text_input("Código de verificación", max_chars=6)
                submitted = st.form_submit_button("Verificar", type="primary", use_container_width=True)
            if submitted:
                _handle_database_verify_code(code)
            if st.button("← Volver al inicio de sesión", key="qct_back_from_verify", use_container_width=True):
                st.session_state.pop(_SESSION_PENDING_USER_ID, None)
                st.session_state.pop(_SESSION_PENDING_PURPOSE, None)
                st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
                st.rerun()
        st.stop()

    if view == _LOGIN_VIEW_RESET:
        with _login_card(
            "Restablecer contraseña",
            "Ingrese el código recibido por correo y su nueva contraseña",
        ):
            dev_code = st.session_state.get(_SESSION_DEV_CODE)
            if auth_dev_show_code() and dev_code and not email_configured():
                st.warning(f"**Modo prueba** — código de recuperación: `{dev_code}`")
            with st.form("qct_reset_form", clear_on_submit=False):
                code = st.text_input("Código de recuperación", max_chars=6)
                new_password = st.text_input("Nueva contraseña", type="password")
                confirm_password = st.text_input("Confirmar contraseña", type="password")
                submitted = st.form_submit_button(
                    "Actualizar contraseña",
                    type="primary",
                    use_container_width=True,
                )
            if submitted:
                _handle_password_reset(code, new_password, confirm_password)
            if st.button("← Volver al inicio de sesión", key="qct_back_from_reset", use_container_width=True):
                st.session_state.pop(_SESSION_PENDING_USER_ID, None)
                st.session_state.pop(_SESSION_PENDING_PURPOSE, None)
                st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
                st.rerun()
        st.stop()

    if view == _LOGIN_VIEW_RECOVER:
        with _login_card(
            "Recuperar contraseña",
            "Le enviaremos un código al correo registrado",
        ):
            with st.form("qct_recover_form", clear_on_submit=False):
                email = st.text_input("Correo electrónico", autocomplete="username")
                submitted = st.form_submit_button(
                    "Enviar código",
                    type="primary",
                    use_container_width=True,
                )
            if submitted:
                _handle_password_recovery_request(email)
            if st.button("← Volver al inicio de sesión", key="qct_back_from_recover", use_container_width=True):
                st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_SIGN_IN
                st.rerun()
        st.stop()

    with _login_card(
        "Inicio de sesión",
        "Quick Control Tower — verificación por correo electrónico",
    ):
        with st.form("qct_login_form", clear_on_submit=False):
            email = st.text_input("Correo electrónico", autocomplete="username")
            password = st.text_input("Contraseña", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Continuar", type="primary", use_container_width=True)

        if submitted:
            _handle_database_sign_in(email, password)

        if st.button("¿Olvidó su contraseña?", key="qct_forgot_password", use_container_width=True):
            st.session_state[_SESSION_LOGIN_VIEW] = _LOGIN_VIEW_RECOVER
            st.rerun()
        st.caption(
            "Tras validar sus credenciales recibirá un código de verificación en su correo. "
            "Cuenta bloqueada tras 3 intentos fallidos."
        )
    st.stop()


def require_login() -> None:
    """Bloquea la página hasta login válido (incluye 2FA cuando aplica)."""
    if auth_disabled():
        return

    if st.session_state.get(_SESSION_OK):
        return

    if auth_mode() == "database":
        _require_database_login()
    else:
        _require_env_login()


def require_company_user() -> None:
    """Solo usuarios internos (company). Llamar después de ``require_login()``."""
    require_login()
    if auth_disabled():
        return
    if is_client_user():
        st.error("No tiene permiso para acceder a esta sección.")
        st.info("Su cuenta de cliente solo puede ver los KPIs de Inbound y Outbound.")
        st.stop()


def render_logout_button() -> None:
    if auth_disabled() or not st.session_state.get(_SESSION_OK):
        return

    user = st.session_state.get(_SESSION_USER, "")
    user_type = st.session_state.get(_SESSION_USER_TYPE, "")
    client = st.session_state.get(_SESSION_CLIENT, "")

    if user:
        role_label = "Compañía" if user_type == "company" else "Cliente"
        st.sidebar.caption(f"Sesión: **{user}** ({role_label})")
        if client:
            st.sidebar.caption(f"Cliente: **{client}**")

    if st.sidebar.button("Cerrar sesión", use_container_width=True):
        _clear_auth_session()
        st.rerun()
