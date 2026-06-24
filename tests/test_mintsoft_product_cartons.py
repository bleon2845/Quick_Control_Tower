"""Tests for Mintsoft product carton ETL helpers."""

from __future__ import annotations

import json

from services.etl.mintsoft_product_carton_select import extract_pallet_sizes, pick_latest_carton


def test_pick_latest_carton_returns_most_recent():
    cartons = [
        {"ID": 1, "Height": 10, "LastUpdated": "2024-01-01T00:00:00Z"},
        {"ID": 2, "Height": 20, "LastUpdated": "2025-06-01T12:00:00Z"},
        {"ID": 3, "Height": 15, "LastUpdated": "2024-12-01T00:00:00Z"},
    ]
    latest = pick_latest_carton(cartons)
    assert latest is not None
    assert latest["ID"] == 2


def test_pick_latest_carton_empty():
    assert pick_latest_carton([]) is None


def test_extract_pallet_sizes_from_product_list():
    product = {
        "ID": 1,
        "SKU": "ABC",
        "PalletSizes": [{"Quantity": 48, "Height": 120}],
    }
    raw = extract_pallet_sizes(product)
    assert raw is not None
    assert json.loads(raw) == [{"Quantity": 48, "Height": 120}]


def test_extract_pallet_sizes_missing():
    assert extract_pallet_sizes({"ID": 1, "SKU": "ABC"}) is None
