"""Tests for the Finances customer catalog payload rules."""

from __future__ import annotations

import pytest

from services.finance_customer_catalog import (
    CustomerCatalogError,
    normalize_catalog_payload,
    _assert_name_available,
)


def _valid_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "nameCustomer": "Acme Logistics LLC",
        "bdm": "Jane Doe",
        "assignedBdm": "John Smith",
        "customerProfile": "Shipper",
        "industry": "Retail",
        "originCountry": "USA",
        "customerLanguage": "English",
        "region": "Southeast",
    }
    payload.update(overrides)
    return payload


def test_normalize_catalog_payload_requires_every_field() -> None:
    with pytest.raises(CustomerCatalogError, match="required"):
        normalize_catalog_payload(_valid_payload(bdm="  "))


def test_normalize_catalog_payload_update_allows_empty_optional_fields() -> None:
    fields = normalize_catalog_payload(
        _valid_payload(customerProfile="", industry="", region=""),
        require_all=False,
    )
    assert fields["name_customer"]
    assert fields["customer_profile"] == ""
    assert fields["industry"] == ""
    assert fields["region"] == ""


def test_normalize_catalog_payload_canonicalizes_name() -> None:
    fields = normalize_catalog_payload(_valid_payload(nameCustomer="  acme   logistics llc "))
    assert fields["name_customer"]
    assert fields["bdm"] == "JANE DOE"
    assert fields["assigned_bdm"] == "JOHN SMITH"


def test_assert_name_available_ignores_current_row() -> None:
    lookup = {"ACME LOGISTICS LLC": "Acme Logistics LLC"}
    _assert_name_available(
        "Acme Logistics LLC",
        existing_lookup=lookup,
        ignore_name="Acme Logistics LLC",
    )


def test_assert_name_available_rejects_duplicate() -> None:
    lookup = {"ACME LOGISTICS LLC": "Acme Logistics LLC"}
    with pytest.raises(CustomerCatalogError, match="already exists"):
        _assert_name_available("acme logistics llc", existing_lookup=lookup)
