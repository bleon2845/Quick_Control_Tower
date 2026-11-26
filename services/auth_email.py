"""Outbound email for login 2FA and password recovery."""

from __future__ import annotations

import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode

from services.app_auth_store import INVITE_CODE_TTL_MINUTES
from services.secrets_env import get_config_value

logger = logging.getLogger(__name__)

__all__ = [
    "email_configured",
    "invite_setup_url",
    "send_email_message",
    "public_app_base_url",
    "send_auth_code_email",
    "send_password_reset_code_email",
    "send_plain_email",
    "send_user_invite_email",
    "smtp_settings_summary",
]


def _truthy(raw: str | None, *, default: bool = False) -> bool:
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes")


def _smtp_settings() -> dict[str, str | int | bool] | None:
    host = get_config_value("SMTP_HOST")
    if not host:
        return None

    port_raw = get_config_value("SMTP_PORT", default="587")
    port = int(str(port_raw).strip())
    use_ssl_raw = get_config_value("SMTP_USE_SSL")
    use_tls_raw = get_config_value("SMTP_USE_TLS", default="true")

    if use_ssl_raw is not None:
        use_ssl = _truthy(use_ssl_raw)
    else:
        use_ssl = port == 465

    if use_ssl:
        use_tls = False
    elif use_tls_raw is not None:
        use_tls = _truthy(use_tls_raw, default=True)
    else:
        use_tls = port == 587

    from_addr = (
        get_config_value("SMTP_FROM")
        or get_config_value("SMTP_USER")
        or "noreply@quickcontroltower.local"
    ).strip()

    return {
        "host": host.strip(),
        "port": port,
        "user": (get_config_value("SMTP_USER") or "").strip(),
        "password": (get_config_value("SMTP_PASSWORD") or "").strip(),
        "from_addr": from_addr,
        "use_tls": use_tls,
        "use_ssl": use_ssl,
    }


def email_configured() -> bool:
    return _smtp_settings() is not None


def smtp_settings_summary() -> str | None:
    """Etiqueta segura para diagnóstico (sin contraseña)."""
    settings = _smtp_settings()
    if settings is None:
        return None
    mode = "SSL" if settings["use_ssl"] else ("STARTTLS" if settings["use_tls"] else "plain")
    user = settings["user"] or "(sin usuario)"
    return f"{settings['host']}:{settings['port']} · {mode} · {user}"


def _send_email(*, to_addr: str, subject: str, body: str) -> None:
    settings = _smtp_settings()
    if settings is None:
        raise RuntimeError(
            "SMTP no está configurado. Defina SMTP_HOST (y SMTP_USER/SMTP_PASSWORD si aplica) "
            "en el entorno o en `.env` / `config/secrets.toml`."
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = str(settings["from_addr"])
    message["To"] = to_addr.strip()
    message.set_content(body)
    _deliver(message, settings)
    logger.info("Auth email sent to %s via %s", to_addr, smtp_settings_summary())


def send_email_message(message: EmailMessage) -> None:
    """Send a prepared message (HTML, inline images). Fills From when it is missing."""
    settings = _smtp_settings()
    if settings is None:
        raise RuntimeError(
            "SMTP no está configurado. Defina SMTP_HOST (y SMTP_USER/SMTP_PASSWORD si aplica) "
            "en el entorno o en `.env` / `config/secrets.toml`."
        )
    if not message["From"]:
        message["From"] = str(settings["from_addr"])
    _deliver(message, settings)


def _deliver(message: EmailMessage, settings: dict[str, str | int | bool]) -> None:
    host = str(settings["host"])
    port = int(settings["port"])
    user = str(settings["user"])
    password = str(settings["password"])
    use_tls = bool(settings["use_tls"])
    use_ssl = bool(settings["use_ssl"])

    try:
        if use_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=30, context=context) as smtp:
                if user:
                    smtp.login(user, password)
                smtp.send_message(message)
        elif use_tls:
            context = ssl.create_default_context()
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                smtp.ehlo()
                smtp.starttls(context=context)
                smtp.ehlo()
                if user:
                    smtp.login(user, password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                if user:
                    smtp.login(user, password)
                smtp.send_message(message)
    except smtplib.SMTPAuthenticationError as exc:
        raise RuntimeError(
            "No se pudo autenticar con el servidor SMTP. Verifique SMTP_USER y SMTP_PASSWORD."
        ) from exc
    except smtplib.SMTPConnectError as exc:
        raise RuntimeError(
            f"No se pudo conectar al servidor SMTP ({host}:{port}). "
            "Revise SMTP_HOST, SMTP_PORT y el firewall de salida."
        ) from exc
    except OSError as exc:
        raise RuntimeError(f"Error de red al enviar correo: {exc}") from exc


def send_plain_email(*, to_addr: str, subject: str, body: str) -> None:
    """Send one plain-text message with the configured SMTP account."""
    _send_email(to_addr=to_addr, subject=subject, body=body)


def _auth_html(*, heading: str, code: str, expires: str, footnote: str) -> str:
    """Same cream/ink layout as the Warehouse hourly email so Outlook does not junk it."""
    safe_code = html.escape(code)
    font = "font-family:Arial,Helvetica,sans-serif;"
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{html.escape(heading)}</title></head>
<body style="margin:0;padding:0;background:#F1EEE6;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F1EEE6;">
<tr><td align="center" style="padding:20px 10px;">
<table role="presentation" width="520" cellpadding="0" cellspacing="0" style="width:100%;max-width:520px;background:#FFFFFF;border-collapse:collapse;">
<tr><td style="padding:18px 24px;background:#141414;">
<div style="{font}font-size:11px;letter-spacing:0.12em;text-transform:uppercase;color:#FDD402;font-weight:700;">Quick Control Tower</div>
</td></tr>
<tr><td style="padding:28px 24px 8px 24px;">
<div style="{font}font-size:18px;font-weight:700;color:#141414;">{html.escape(heading)}</div>
<div style="{font}font-size:13px;color:#4A4740;padding-top:8px;line-height:1.45;">Use this code on the sign-in screen. {html.escape(expires)}</div>
</td></tr>
<tr><td style="padding:16px 24px 8px 24px;">
<div style="{font}font-size:32px;letter-spacing:0.28em;font-weight:700;color:#141414;background:#F4F1E8;border:1px solid #EFEBE2;text-align:center;padding:16px 8px;">{safe_code}</div>
</td></tr>
<tr><td style="padding:18px 24px 24px 24px;">
<div style="{font}font-size:11px;color:#8A857A;line-height:1.5;">{html.escape(footnote)}</div>
</td></tr>
</table></td></tr></table></body></html>"""


def _send_auth_notice(*, to_addr: str, subject: str, text: str, html_body: str) -> None:
    settings = _smtp_settings()
    if settings is None:
        raise RuntimeError(
            "SMTP no está configurado. Defina SMTP_HOST (y SMTP_USER/SMTP_PASSWORD si aplica) "
            "en el entorno o en `.env` / `config/secrets.toml`."
        )
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = str(settings["from_addr"])
    message["To"] = to_addr.strip()
    message.set_content(text)
    message.add_alternative(html_body, subtype="html")
    _deliver(message, settings)
    logger.info("Auth email sent to %s via %s", to_addr, smtp_settings_summary())


def send_auth_code_email(*, to_addr: str, code: str) -> None:
    text = (
        "Quick Control Tower\n\n"
        f"Your sign-in code is {code}.\n\n"
        "It expires in 10 minutes. If you did not try to sign in, ignore this email.\n"
    )
    _send_auth_notice(
        to_addr=to_addr,
        subject="Quick Control Tower — sign-in",
        text=text,
        html_body=_auth_html(
            heading="Sign-in code",
            code=code,
            expires="It expires in 10 minutes.",
            footnote="If you did not try to sign in to Quick Control Tower, ignore this email.",
        ),
    )


def send_password_reset_code_email(*, to_addr: str, code: str) -> None:
    text = (
        "Quick Control Tower\n\n"
        f"Your password reset code is {code}.\n\n"
        "It expires in 15 minutes. If you did not request this, ignore this email.\n"
    )
    _send_auth_notice(
        to_addr=to_addr,
        subject="Quick Control Tower — password",
        text=text,
        html_body=_auth_html(
            heading="Password reset",
            code=code,
            expires="It expires in 15 minutes.",
            footnote="If you did not request a password change, ignore this email.",
        ),
    )


def public_app_base_url() -> str | None:
    raw = (get_config_value("QCT_PUBLIC_APP_URL") or "").strip()
    if not raw:
        return None
    return raw.rstrip("/")


def invite_setup_url(email: str) -> str | None:
    base = public_app_base_url()
    if not base:
        return None
    query = urlencode({"email": email.strip().lower()})
    return f"{base}/auth/setup-password?{query}"


def send_user_invite_email(
    *,
    to_addr: str,
    first_name: str,
    code: str,
    profile_label: str,
    setup_url: str | None = None,
) -> None:
    ttl_hours = max(1, INVITE_CODE_TTL_MINUTES // 60)
    resolved_url = setup_url or invite_setup_url(to_addr)
    if resolved_url:
        open_step = (
            "1. Abra el formulario de creación de contraseña:\n"
            f"   {resolved_url}\n"
        )
    else:
        open_step = (
            "1. Abra Quick Control Tower y, en la pantalla de acceso, "
            'elija "Crear contraseña".\n'
        )
    body = (
        "Quick Control Tower — invitación de acceso\n\n"
        f"Hola {first_name},\n\n"
        f"Se ha creado su cuenta como {profile_label} en Quick Control Tower.\n\n"
        "Para activar su acceso:\n"
        f"{open_step}"
        f"2. Ingrese su correo y este código de acceso: {code}\n"
        "3. Defina una contraseña segura (mínimo 8 caracteres).\n\n"
        f"Este código expira en {ttl_hours} horas. Después de crear su contraseña "
        "podrá iniciar sesión con su correo, la contraseña establecida y el código "
        "de verificación que recibirá por email.\n"
    )
    _send_email(
        to_addr=to_addr,
        subject="Quick Control Tower — invitación de acceso",
        body=body,
    )
