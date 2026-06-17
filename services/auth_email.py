"""Outbound email for login 2FA and password recovery."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from services.secrets_env import get_config_value

logger = logging.getLogger(__name__)

__all__ = [
    "email_configured",
    "send_auth_code_email",
    "send_password_reset_code_email",
]


def _smtp_settings() -> dict[str, str | int | bool] | None:
    host = get_config_value("SMTP_HOST")
    if not host:
        return None
    port_raw = get_config_value("SMTP_PORT", default="587")
    use_tls_raw = get_config_value("SMTP_USE_TLS", default="true")
    return {
        "host": host.strip(),
        "port": int(str(port_raw).strip()),
        "user": (get_config_value("SMTP_USER") or "").strip(),
        "password": (get_config_value("SMTP_PASSWORD") or "").strip(),
        "from_addr": (
            get_config_value("SMTP_FROM")
            or get_config_value("SMTP_USER")
            or "noreply@quickcontroltower.local"
        ).strip(),
        "use_tls": str(use_tls_raw).strip().lower() in ("1", "true", "yes"),
    }


def email_configured() -> bool:
    return _smtp_settings() is not None


def _send_email(*, to_addr: str, subject: str, body: str) -> None:
    settings = _smtp_settings()
    if settings is None:
        raise RuntimeError(
            "SMTP is not configured. Set SMTP_HOST (and SMTP_USER/SMTP_PASSWORD if required) "
            "in the environment or .streamlit/secrets.toml."
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = str(settings["from_addr"])
    message["To"] = to_addr.strip()
    message.set_content(body)

    host = str(settings["host"])
    port = int(settings["port"])
    user = str(settings["user"])
    password = str(settings["password"])
    use_tls = bool(settings["use_tls"])

    if use_tls:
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

    logger.info("Auth email sent to %s", to_addr)


def send_auth_code_email(*, to_addr: str, code: str) -> None:
    body = (
        "Quick Control Tower — verification code\n\n"
        f"Your login verification code is: {code}\n\n"
        "This code expires in 10 minutes. If you did not request this login, "
        "you can ignore this email.\n"
    )
    _send_email(
        to_addr=to_addr,
        subject="Quick Control Tower — login verification code",
        body=body,
    )


def send_password_reset_code_email(*, to_addr: str, code: str) -> None:
    body = (
        "Quick Control Tower — password recovery\n\n"
        f"Your password reset code is: {code}\n\n"
        "This code expires in 15 minutes. If you did not request a password reset, "
        "you can ignore this email.\n"
    )
    _send_email(
        to_addr=to_addr,
        subject="Quick Control Tower — password reset code",
        body=body,
    )
