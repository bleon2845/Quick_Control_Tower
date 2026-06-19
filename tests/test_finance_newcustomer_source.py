"""Tests for new-customer source flag (manual vs QuickBooks)."""

from __future__ import annotations

from services.finance_newcustomer_source import (
    is_newcustomer_manual_source,
    set_newcustomer_source_manual,
    set_newcustomer_source_quickbooks,
)


def test_is_newcustomer_manual_source(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.finance_newcustomer_source.get_newcustomer_source",
        lambda **_: "manual",
    )
    assert is_newcustomer_manual_source() is True

    monkeypatch.setattr(
        "services.finance_newcustomer_source.get_newcustomer_source",
        lambda **_: "quickbooks",
    )
    assert is_newcustomer_manual_source() is False


def test_set_newcustomer_source_persists_value(monkeypatch) -> None:
    stored: dict[str, str] = {}

    def fake_set(source: str, *, eng=None) -> None:
        stored["source"] = source

    monkeypatch.setattr(
        "services.finance_newcustomer_source._set_newcustomer_source",
        fake_set,
    )
    set_newcustomer_source_manual()
    assert stored["source"] == "manual"
    set_newcustomer_source_quickbooks()
    assert stored["source"] == "quickbooks"
