"""Tests for client_short_name resolution from mintsoft_client."""

from __future__ import annotations

from services.etl.mintsoft_client_shortname_lookup import resolve_client_short_name


def test_resolve_client_short_name_prefers_api() -> None:
    name = resolve_client_short_name(42, "FROM API", lookup={42: "CATALOG"})
    assert name == "FROM API"


def test_resolve_client_short_name_falls_back_to_catalog() -> None:
    name = resolve_client_short_name(42, None, lookup={42: "CATALOG"})
    assert name == "CATALOG"


def test_resolve_client_short_name_empty_api_uses_catalog() -> None:
    name = resolve_client_short_name(42, "   ", lookup={42: "CATALOG"})
    assert name == "CATALOG"
