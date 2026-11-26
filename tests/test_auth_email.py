"""Tests for SMTP auth email helpers."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from services import auth_email


def test_email_configured_false_without_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SMTP_HOST", raising=False)
    with patch.object(auth_email, "get_config_value", return_value=None):
        assert auth_email.email_configured() is False


def test_email_configured_true_with_host(monkeypatch: pytest.MonkeyPatch) -> None:
    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USE_TLS": "true",
        }.get(key, kwargs.get("default")),
    ):
        assert auth_email.email_configured() is True


def test_smtp_settings_use_ssl_on_port_465() -> None:
    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "465",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "SMTP_FROM": "noreply@example.com",
        }.get(key, kwargs.get("default")),
    ):
        settings = auth_email._smtp_settings()
        assert settings is not None
        assert settings["use_ssl"] is True
        assert settings["use_tls"] is False


@patch("services.auth_email.smtplib.SMTP")
def test_send_auth_code_email_uses_starttls(mock_smtp: MagicMock) -> None:
    smtp_instance = MagicMock()
    mock_smtp.return_value.__enter__.return_value = smtp_instance

    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USE_TLS": "true",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "SMTP_FROM": "noreply@example.com",
        }.get(key, kwargs.get("default")),
    ):
        auth_email.send_auth_code_email(to_addr="test@example.com", code="123456")

    smtp_instance.starttls.assert_called_once()
    smtp_instance.login.assert_called_once_with("user@example.com", "secret")
    smtp_instance.send_message.assert_called_once()
    sent = smtp_instance.send_message.call_args.args[0]
    assert sent["Subject"] == "Quick Control Tower — sign-in"
    assert sent.get_content_type() == "multipart/alternative"
    payloads = sent.get_payload()
    assert any(part.get_content_type() == "text/html" for part in payloads)
    html_body = next(part.get_content() for part in payloads if part.get_content_type() == "text/html")
    assert "123456" in html_body


@patch("services.auth_email.smtplib.SMTP")
def test_send_auth_code_email_plain_smtp_for_mailpit(mock_smtp: MagicMock) -> None:
    """Mailpit escucha en 1025 sin TLS ni autenticación."""
    smtp_instance = MagicMock()
    mock_smtp.return_value.__enter__.return_value = smtp_instance

    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "SMTP_HOST": "mailpit",
            "SMTP_PORT": "1025",
            "SMTP_USE_TLS": "false",
            "SMTP_USE_SSL": "false",
            "SMTP_FROM": "noreply@example.com",
        }.get(key, kwargs.get("default")),
    ):
        auth_email.send_auth_code_email(to_addr="test@example.com", code="123456")

    smtp_instance.starttls.assert_not_called()
    smtp_instance.login.assert_not_called()
    smtp_instance.send_message.assert_called_once()


@patch("services.auth_email.smtplib.SMTP_SSL")
def test_send_auth_code_email_uses_ssl(mock_smtp_ssl: MagicMock) -> None:
    smtp_instance = MagicMock()
    mock_smtp_ssl.return_value.__enter__.return_value = smtp_instance

    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "465",
            "SMTP_USE_SSL": "true",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "SMTP_FROM": "noreply@example.com",
        }.get(key, kwargs.get("default")),
    ):
        auth_email.send_auth_code_email(to_addr="test@example.com", code="123456")

    mock_smtp_ssl.assert_called_once()
    smtp_instance.login.assert_called_once()
    smtp_instance.send_message.assert_called_once()


@patch("services.auth_email._send_email")
def test_send_user_invite_email_includes_setup_url_and_code(mock_send) -> None:
    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "QCT_PUBLIC_APP_URL": "https://tower.example.com",
        }.get(key, kwargs.get("default")),
    ):
        auth_email.send_user_invite_email(
            to_addr="jane@example.com",
            first_name="Jane",
            code="654321",
            profile_label="Analista",
        )

    mock_send.assert_called_once()
    kwargs = mock_send.call_args.kwargs
    body = kwargs["body"]
    assert "654321" in body
    assert "https://tower.example.com/auth/setup-password?email=jane%40example.com" in body
    assert "24 horas" in body


def test_invite_setup_url_encodes_email() -> None:
    with patch.object(
        auth_email,
        "get_config_value",
        side_effect=lambda key, **kwargs: {
            "QCT_PUBLIC_APP_URL": "https://tower.example.com/",
        }.get(key, kwargs.get("default")),
    ):
        assert (
            auth_email.invite_setup_url("Jane.Doe@Example.com")
            == "https://tower.example.com/auth/setup-password?email=jane.doe%40example.com"
        )


def test_invite_setup_url_none_without_public_url() -> None:
    with patch.object(auth_email, "get_config_value", return_value=None):
        assert auth_email.invite_setup_url("jane@example.com") is None
