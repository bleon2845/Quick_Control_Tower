"""Tests for container pallet validation."""

from __future__ import annotations

import pandas as pd

from services.container_pallet_validation import (
    apply_pallet_calculations_to_records,
    format_pallet_sizes_display,
    parse_units_per_pallet,
)


def test_parse_units_per_pallet_list():
    raw = [{"Quantity": 80}, {"Quantity": 100}]
    assert parse_units_per_pallet(raw) == 100


def test_format_pallet_sizes_display():
    assert format_pallet_sizes_display([{"Quantity": 48}]) == "48 units/pallet"


def test_apply_pallet_calculations_to_records():
    records = [
        {
            "client_id": 1,
            "asn_id": 10,
            "item_sku": "SKU-A",
            "item_name": "A",
            "item_quantityexpected": 250,
            "carton_quantity": 10,
            "pallet_sizes": [{"Quantity": 100}],
        },
        {
            "client_id": 1,
            "asn_id": 10,
            "item_sku": "SKU-B",
            "item_name": "B",
            "item_quantityexpected": 130,
            "carton_quantity": 5,
            "pallet_sizes": [{"Quantity": 100}],
        },
    ]
    enriched = apply_pallet_calculations_to_records(records)
    by_sku = {r["item_sku"]: r for r in enriched}
    assert by_sku["SKU-A"]["calc_mono_pallets"] == 2
    assert by_sku["SKU-A"]["asn_multi_pallets"] == 1
    assert by_sku["SKU-B"]["calc_mono_pallets"] == 1
    assert by_sku["SKU-A"]["asn_mono_pallets_total"] == 3
