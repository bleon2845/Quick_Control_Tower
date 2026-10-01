"""Tests de configuración QuickBooks Online."""

from __future__ import annotations

import pytest

from services.quickbooks_config import load_quickbooks_settings, resolve_companies


def test_load_quickbooks_settings_requires_company(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QB_CLIENT_ID", "cid")
    monkeypatch.setenv("QB_CLIENT_SECRET", "secret")
    monkeypatch.delenv("QB_BLUE_JAY_REALM_ID", raising=False)
    monkeypatch.delenv("QB_BLUE_JAY_REFRESH_TOKEN", raising=False)
    monkeypatch.delenv("QB_QUICK_LOGISTICS_REALM_ID", raising=False)
    monkeypatch.delenv("QB_QUICK_LOGISTICS_REFRESH_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="al menos una compañía"):
        load_quickbooks_settings()


def test_load_quickbooks_settings_incomplete_company(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QB_CLIENT_ID", "cid")
    monkeypatch.setenv("QB_CLIENT_SECRET", "secret")
    monkeypatch.setenv("QB_BLUE_JAY_REALM_ID", "realm-bj")
    monkeypatch.delenv("QB_BLUE_JAY_REFRESH_TOKEN", raising=False)
    monkeypatch.delenv("QB_QUICK_LOGISTICS_REALM_ID", raising=False)
    monkeypatch.delenv("QB_QUICK_LOGISTICS_REFRESH_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="incompleta"):
        load_quickbooks_settings()


def test_load_quickbooks_settings_one_company(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QB_CLIENT_ID", "cid")
    monkeypatch.setenv("QB_CLIENT_SECRET", "secret")
    monkeypatch.setenv("QB_ENVIRONMENT", "sandbox")
    monkeypatch.setenv("QB_BLUE_JAY_REALM_ID", "realm-bj")
    monkeypatch.setenv("QB_BLUE_JAY_REFRESH_TOKEN", "refresh-bj")
    monkeypatch.delenv("QB_QUICK_LOGISTICS_REALM_ID", raising=False)
    monkeypatch.delenv("QB_QUICK_LOGISTICS_REFRESH_TOKEN", raising=False)

    settings = load_quickbooks_settings()
    assert settings.environment == "sandbox"
    assert "sandbox-quickbooks.api.intuit.com" in settings.api_base_url
    assert len(settings.companies) == 1
    assert settings.companies[0].entity == "Blue Jay Trucking"
    assert settings.companies[0].refresh_token == "refresh-bj"
    assert settings.companies[0].env_refresh_token == "refresh-bj"
    assert resolve_companies(settings, "blue_jay")[0].realm_id == "realm-bj"
