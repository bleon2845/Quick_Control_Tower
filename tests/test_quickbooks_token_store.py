"""Tests del almacén PostgreSQL del refresh token QBO."""

from __future__ import annotations

import pytest

from services.quickbooks_config import QuickbooksCompany
from services import quickbooks_token_store as store


def _company() -> QuickbooksCompany:
    return QuickbooksCompany(
        key="blue_jay",
        entity="Blue Jay Trucking",
        realm_id="realm-1",
        refresh_token="env-token",
        env_refresh_token="env-token",
    )


def test_resolve_prefers_stored_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(store, "seed_refresh_token_if_absent", lambda *a, **k: None)
    monkeypatch.setattr(store, "load_stored_refresh_token", lambda key, **k: "db-token")
    resolved = store.resolve_company_refresh_tokens((_company(),))
    assert resolved[0].refresh_token == "db-token"
    assert resolved[0].env_refresh_token == "env-token"


def test_resolve_keeps_env_when_store_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(store, "seed_refresh_token_if_absent", lambda *a, **k: None)
    monkeypatch.setattr(store, "load_stored_refresh_token", lambda key, **k: None)
    company = _company()
    resolved = store.resolve_company_refresh_tokens((company,))
    assert resolved[0].refresh_token == "env-token"


def test_persist_skips_blank_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        store,
        "ensure_quickbooks_oauth_token_schema",
        lambda **k: (_ for _ in ()).throw(AssertionError("no debe tocar la BD")),
    )
    store.persist_refresh_token(
        company_key="blue_jay",
        realm_id="realm-1",
        refresh_token="  ",
    )
