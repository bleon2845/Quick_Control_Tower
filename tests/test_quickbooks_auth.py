"""Tests de renovación OAuth QuickBooks (persistencia del refresh token)."""

from __future__ import annotations

import pytest

from services.api import quickbooks_auth as auth
from services.quickbooks_config import QuickbooksCompany, QuickbooksSettings


def _company() -> QuickbooksCompany:
    return QuickbooksCompany(
        key="blue_jay",
        entity="Blue Jay Trucking",
        realm_id="realm-1",
        refresh_token="env-refresh",
        env_refresh_token="env-refresh",
    )


def _settings(company: QuickbooksCompany) -> QuickbooksSettings:
    return QuickbooksSettings(
        client_id="cid",
        client_secret="secret",
        environment="sandbox",
        api_base_url="https://sandbox-quickbooks.api.intuit.com",
        token_url="https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
        minor_version="75",
        accounting_method="Accrual",
        companies=(company,),
    )


@pytest.fixture(autouse=True)
def _reset_auth_state() -> None:
    auth._cache.clear()
    auth._live_refresh.clear()
    yield
    auth._cache.clear()
    auth._live_refresh.clear()


def test_persists_rotated_refresh_without_printing_it(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    company = _company()
    persisted: dict[str, str] = {}

    monkeypatch.setattr(auth, "_resolve_refresh_token", lambda _company: "old-refresh")
    monkeypatch.setattr(
        auth,
        "_fetch_access_token",
        lambda _settings, _company, *, refresh_token: (
            "access-1",
            3600,
            "rotated-secret-token",
        ),
    )

    def _persist(**kwargs: str) -> None:
        persisted.update(kwargs)

    monkeypatch.setattr(
        "services.quickbooks_token_store.persist_refresh_token",
        _persist,
    )

    token = auth.get_quickbooks_access_token(_settings(company), company)
    out = capsys.readouterr().out
    assert token == "access-1"
    assert persisted["company_key"] == "blue_jay"
    assert persisted["refresh_token"] == "rotated-secret-token"
    assert "rotated-secret-token" not in out
    assert "old-refresh" not in out
    assert auth._live_refresh[company.realm_id] == "rotated-secret-token"


def test_does_not_persist_when_refresh_does_not_rotate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    company = _company()
    calls: list[dict[str, str]] = []
    monkeypatch.setattr(auth, "_resolve_refresh_token", lambda _company: "same-refresh")
    monkeypatch.setattr(
        auth,
        "_fetch_access_token",
        lambda _settings, _company, *, refresh_token: ("access-1", 3600, "same-refresh"),
    )
    monkeypatch.setattr(
        "services.quickbooks_token_store.persist_refresh_token",
        lambda **kwargs: calls.append(kwargs),
    )

    auth.get_quickbooks_access_token(_settings(company), company)
    assert calls == []
    assert auth._live_refresh[company.realm_id] == "same-refresh"


def test_retries_env_token_after_invalid_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    company = _company()
    used: list[str] = []
    persisted: dict[str, str] = {}

    def _fetch(_settings: QuickbooksSettings, _company: QuickbooksCompany, *, refresh_token: str):
        used.append(refresh_token)
        if refresh_token == "db-stale":
            raise auth.QuickbooksAuthError(
                "OAuth QuickBooks falló (HTTP 400) para Blue Jay Trucking: "
                "{'error': 'invalid_grant'}"
            )
        return "access-2", 3600, "env-rotated"

    monkeypatch.setattr(auth, "_resolve_refresh_token", lambda _company: "db-stale")
    monkeypatch.setattr(auth, "_fetch_access_token", _fetch)
    monkeypatch.setattr(
        "services.quickbooks_token_store.persist_refresh_token",
        lambda **kwargs: persisted.update(kwargs),
    )

    token = auth.get_quickbooks_access_token(_settings(company), company)
    assert token == "access-2"
    assert used == ["db-stale", "env-refresh"]
    assert persisted["refresh_token"] == "env-rotated"


def _raise_invalid_grant():
    raise auth.QuickbooksAuthError("invalid_grant")


def test_invalid_grant_without_env_fallback_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    company = QuickbooksCompany(
        key="blue_jay",
        entity="Blue Jay Trucking",
        realm_id="realm-1",
        refresh_token="same",
        env_refresh_token="same",
    )
    monkeypatch.setattr(auth, "_resolve_refresh_token", lambda _company: "same")
    monkeypatch.setattr(
        auth,
        "_fetch_access_token",
        lambda *_a, **_k: (_raise_invalid_grant()),
    )
    with pytest.raises(auth.QuickbooksAuthError, match="invalid_grant"):
        auth.get_quickbooks_access_token(_settings(company), company)
