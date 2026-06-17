"""Tests for finance DB error messages."""

from __future__ import annotations

from sqlalchemy.exc import OperationalError

from services.finance_analytics_persist import finance_db_operational_hint


class _FakeOrig(Exception):
    pass


def _operational_error(message: str) -> OperationalError:
    return OperationalError("stmt", {}, _FakeOrig(message))


def test_finance_db_operational_hint_shows_real_dns_error() -> None:
    err = _operational_error(
        'could not translate host name "bi-smart.example.com" to address: '
        "Name or service not known"
    )
    text = finance_db_operational_hint(err)
    assert "DATABASE_URL" in text
    assert "could not translate host name" in text
    assert "BI_SMART" not in text
    assert "Sugerencia:" in text
    assert "VPN" in text


def test_finance_db_operational_hint_shows_auth_error() -> None:
    err = _operational_error("password authentication failed for user \"admin_usa\"")
    text = finance_db_operational_hint(err)
    assert "password authentication failed" in text
    assert "contraseña" in text.lower() or "contraseña" in text
