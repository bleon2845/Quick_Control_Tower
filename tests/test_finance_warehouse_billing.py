"""Warehouse tariff, PalletSizes join, and Benecasa receiving billing."""

from __future__ import annotations

import pandas as pd

from services.etl.mintsoft_asn_pallets import (
    build_product_pallet_lookups,
    compute_qty_pallets,
    parse_pallet_sizes,
    resolve_pallet_sizes,
)
from services.finance_warehouse_billing import compute_benecasa_receiving_lines, warehouse_billing_visible
from services.finance_warehouse_storage import (
    compute_storage_lines,
    compute_storage_qty_pallets,
    occupancy_pct,
)
from services.finance_warehouse_tariff import (
    normalize_warehouse_tariff_df,
    parse_warehouse_tariff_file,
    outbound_pallet_fee_for_client,
    receiving_pallet_fee_for_client,
    storage_pallet_fee_for_client,
    validate_warehouse_tariff_df,
)


def test_parse_warehouse_tariff_maps_headers() -> None:
    csv = b"Client,Service,Item,Fee\nBenecasa,Receiving,In x Pallet,35\n"
    df = parse_warehouse_tariff_file(csv, filename="tariff.csv")
    ok, errors = validate_warehouse_tariff_df(df)
    assert ok is True
    assert errors == []
    normalized = normalize_warehouse_tariff_df(df)
    assert normalized.iloc[0]["client_key"] == "BENECASA"
    assert normalized.iloc[0]["fee"] == 35.0


def test_receiving_pallet_fee_prefers_in_x_pallet() -> None:
    tariff = pd.DataFrame(
        [
            {
                "client": "Benecasa",
                "service": "Receiving",
                "item": "In x Pallet",
                "fee": 35,
                "client_key": "BENECASA",
                "service_key": "RECEIVING",
                "item_key": "IN X PALLET",
            },
            {
                "client": "Benecasa",
                "service": "Storage",
                "item": "Pallet (up to 48 x 40 x 60 inches)",
                "fee": 24,
                "client_key": "BENECASA",
                "service_key": "STORAGE",
                "item_key": "PALLET",
            },
            {
                "client": "Benecasa",
                "service": "Outbound",
                "item": "Out Pallet",
                "fee": 17,
                "client_key": "BENECASA",
                "service_key": "OUTBOUND",
                "item_key": "OUT PALLET",
            },
        ]
    )
    assert receiving_pallet_fee_for_client(tariff, client_key="benecasa") == 35.0
    assert storage_pallet_fee_for_client(tariff, client_key="benecasa") == 24.0
    assert outbound_pallet_fee_for_client(tariff, client_key="benecasa") == 17.0


def test_parse_pallet_sizes_numeric_and_ignores_dimensions() -> None:
    assert parse_pallet_sizes("576") == 576.0
    assert parse_pallet_sizes(48) == 48.0
    assert parse_pallet_sizes("48x40") is None
    assert parse_pallet_sizes("") is None


def test_compute_qty_pallets_divides_booked_by_pallet_sizes() -> None:
    assert compute_qty_pallets(2800, "1000") == 2.8
    assert compute_qty_pallets(2800, "48x40") is None


def test_product_lookup_joins_by_id_then_sku() -> None:
    products = [
        {"ID": 11, "SKU": "BC-16450", "PalletSizes": "1000"},
        {"Id": 22, "sku": "BC-OTHER", "PalletSizes": "40"},
    ]
    by_id, by_sku = build_product_pallet_lookups(products)
    assert resolve_pallet_sizes(product_id=11, sku="X", by_id=by_id, by_sku=by_sku) == "1000"
    assert resolve_pallet_sizes(product_id=None, sku="bc-other", by_id=by_id, by_sku=by_sku) == "40"
    assert resolve_pallet_sizes(product_id=99, sku="NOPE", by_id=by_id, by_sku=by_sku) is None


def test_benecasa_qty_pallets_from_asn_columns() -> None:
    asn = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "asn_id": 10,
                "sku": "BC-16450",
                "quantity_booked": 2800,
                "booked_in_date": "2026-10-01",
                "pallet_sizes": "1000",
                "qty_pallets": 2.8,
                "item_name": "Sample",
            }
        ]
    )
    report = compute_benecasa_receiving_lines(asn, fee=35)
    assert report.iloc[0]["Qty Pallets"] == 2.8
    assert report.iloc[0]["Amount"] == 98.0
    assert report.iloc[0]["Status"] == "OK"
    assert report.iloc[0]["PalletSizes"] == "1000"
    assert bool(report.iloc[0]["highlightMissingPalletSizes"]) is False


def test_benecasa_missing_pallet_sizes_is_flagged() -> None:
    asn = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "asn_id": 11,
                "sku": "BC-UNKNOWN",
                "quantity_booked": 100,
                "booked_in_date": "2026-10-01",
                "pallet_sizes": None,
                "qty_pallets": None,
            }
        ]
    )
    report = compute_benecasa_receiving_lines(asn, fee=35)
    assert report.iloc[0]["Status"] == "MISSING PALLET SIZES"
    assert report.iloc[0]["Amount"] is None
    assert bool(report.iloc[0]["highlightMissingPalletSizes"]) is True


def test_warehouse_billing_visible_for_wh_quick_only() -> None:
    assert warehouse_billing_visible("All") is True
    assert warehouse_billing_visible("WH QUICK") is True
    assert warehouse_billing_visible("TRANSFER") is False


def test_storage_allocation_bills_one_pallet_when_occupancy_at_or_below_100() -> None:
    assert occupancy_pct(180, "192") == 93.8
    assert compute_storage_qty_pallets(180, "192", "Allocation") == 1.0
    assert compute_storage_qty_pallets(192, "192", "Allocation") == 1.0


def test_storage_allocation_qty_pallets_is_always_one() -> None:
    assert occupancy_pct(672, "48") == 1400.0
    assert compute_storage_qty_pallets(672, "48", "Allocation") == 1.0
    assert compute_storage_qty_pallets(72, "48", "Allocation") == 1.0


def test_storage_quarantine_divides_quantity_by_pallet_sizes() -> None:
    assert compute_storage_qty_pallets(2, "20", "Quarantine") == 0.1
    assert compute_storage_qty_pallets(40, "48", "quarantine") == 0.8


def test_storage_missing_pallet_sizes() -> None:
    assert compute_storage_qty_pallets(10, None, "Allocation") == 1.0
    assert compute_storage_qty_pallets(10, "48x40", "Quarantine") is None


def test_storage_lines_apply_storage_fee_by_type() -> None:
    locations = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-02-C1",
                "location_type": "BULK",
                "type": "Allocation",
                "sku": "BC-98871",
                "product_name": "Pot",
                "quantity": 180,
                "pallet_sizes": "192",
                "occupancy_pct": 93.8,
                "qty_pallets": 1.0,
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-02-B1",
                "location_type": "PICK",
                "type": "Quarantine",
                "sku": "BC-83802",
                "product_name": "Game",
                "quantity": 2,
                "pallet_sizes": "20",
                "occupancy_pct": 10.0,
                "qty_pallets": 0.1,
            },
        ]
    )
    report = compute_storage_lines(locations, fee=24)
    alloc = report[report["Type"] == "Allocation"].iloc[0]
    quar = report[report["Type"] == "Quarantine"].iloc[0]
    assert alloc["Amount"] == 24.0
    assert alloc["Status"] == "OK"
    assert bool(alloc["highlightMissingPalletSizes"]) is False
    assert quar["Amount"] == 2.4
    assert quar["Qty Pallets"] == 0.1


def test_storage_allocation_one_pallet_per_location_with_two_skus() -> None:
    locations = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-01-A1",
                "location_type": "BULK",
                "type": "Allocation",
                "sku": "BC-AAA",
                "product_name": "A",
                "quantity": 10,
                "pallet_sizes": "48",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-01-A1",
                "location_type": "BULK",
                "type": "Allocation",
                "sku": "BC-BBB",
                "product_name": "B",
                "quantity": 20,
                "pallet_sizes": "48",
            },
        ]
    )
    report = compute_storage_lines(locations, fee=24)
    assert float(report["_qty_pallets"].sum()) == 1.0
    assert int((report["Qty Pallets"] == 1.0).sum()) == 1
    assert int((report["Qty Pallets"] == 0.0).sum()) == 1
    assert round(float(report["_amount"].sum()), 2) == 24.0
    charged = report[report["Qty Pallets"] == 1.0].iloc[0]
    duplicate = report[report["Qty Pallets"] == 0.0].iloc[0]
    assert charged["Status"] == "OK"
    assert duplicate["Status"] == "Location Duplied"
    assert duplicate["Amount"] == 0.0
    assert bool(duplicate["highlightMissingPalletSizes"]) is False


def test_storage_missing_pallet_sizes_highlights_sku() -> None:
    locations = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-09",
                "location_type": "BULK",
                "type": "Quarantine",
                "sku": "BC-MISS",
                "product_name": "Missing",
                "quantity": 10,
                "pallet_sizes": None,
            }
        ]
    )
    report = compute_storage_lines(locations, fee=24)
    assert report.iloc[0]["Status"] == "MISSING PALLET SIZES"
    assert bool(report.iloc[0]["highlightMissingPalletSizes"]) is True


def test_outbound_bills_number_of_parcels_once_per_order() -> None:
    from services.finance_warehouse_outbound import compute_outbound_lines

    orders = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "order_id": 262862,
                "order_number": "ORD0262862",
                "item_sku": "BC-AAA",
                "item_name": "A",
                "item_quantity": 10,
                "number_of_parcels": 8,
                "despatch_date": "2026-10-02",
            },
            {
                "client_shortname": "BENECASA",
                "order_id": 262862,
                "order_number": "ORD0262862",
                "item_sku": "BC-BBB",
                "item_name": "B",
                "item_quantity": 4,
                "number_of_parcels": 8,
                "despatch_date": "2026-10-02",
            },
        ]
    )
    report = compute_outbound_lines(orders, fee=17)
    assert float(report["_qty_pallets"].sum()) == 8.0
    assert int((report["Qty Pallets"] == 8.0).sum()) == 1
    assert int((report["Qty Pallets"] == 0.0).sum()) == 1
    assert round(float(report["_amount"].sum()), 2) == 136.0
    billed = report[report["Qty Pallets"] == 8.0].iloc[0]
    assert billed["NumberOfParcels"] == 8.0
    assert billed["Status"] == "OK"


def test_outbound_missing_parcels_highlights_order() -> None:
    from services.finance_warehouse_outbound import compute_outbound_lines

    orders = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "order_id": 1,
                "order_number": "ORD-MISS",
                "item_sku": "BC-MISS",
                "item_quantity": 1,
                "number_of_parcels": None,
                "despatch_date": "2026-10-01",
            }
        ]
    )
    report = compute_outbound_lines(orders, fee=17)
    assert report.iloc[0]["Status"] == "MISSING PARCELS"
    assert bool(report.iloc[0]["highlightMissingParcels"]) is True
    assert report.iloc[0]["Amount"] is None


def test_benecasa_non_quarantine_locations_with_more_than_two_skus() -> None:
    from services.finance_warehouse_storage import benecasa_non_quarantine_sku_alerts

    locations = pd.DataFrame(
        [
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-01-A1",
                "type": "Allocation",
                "sku": "BC-1",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-01-A1",
                "type": "Allocation",
                "sku": "BC-2",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-01-A1",
                "type": "Allocation",
                "sku": "BC-3",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-02-B1",
                "type": "Quarantine",
                "sku": "BC-Q1",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-02-B1",
                "type": "quarantine",
                "sku": "BC-Q2",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-02-B1",
                "type": "QUARANTINE",
                "sku": "BC-Q3",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-03",
                "type": "Allocation",
                "sku": "BC-A",
            },
            {
                "client_shortname": "BENECASA",
                "warehouse": "QUICK MIAMI",
                "location": "L-03",
                "type": "Allocation",
                "sku": "bc-a",
            },
            {
                "client_shortname": "OTHER",
                "warehouse": "QUICK MIAMI",
                "location": "L-99",
                "type": "Allocation",
                "sku": "X1",
            },
            {
                "client_shortname": "OTHER",
                "warehouse": "QUICK MIAMI",
                "location": "L-99",
                "type": "Allocation",
                "sku": "X2",
            },
            {
                "client_shortname": "OTHER",
                "warehouse": "QUICK MIAMI",
                "location": "L-99",
                "type": "Allocation",
                "sku": "X3",
            },
        ]
    )
    alerts = benecasa_non_quarantine_sku_alerts(locations)
    assert alerts == [
        {
            "client": "BENECASA",
            "warehouse": "QUICK MIAMI",
            "location": "L-01-A1",
            "type": "Allocation",
            "skuCount": 3,
        }
    ]
    assert benecasa_non_quarantine_sku_alerts(pd.DataFrame()) == []


def test_warehouse_change_pct_vs_prior_month() -> None:
    from services.finance_warehouse_billing import _change_pct, _prior_year_tail

    assert _change_pct(120, 100) == 20.0
    assert _change_pct(80, 100) == -20.0
    assert _change_pct(0, 0) == 0.0
    assert _change_pct(50, 0) == 100.0
    assert _change_pct(10, None) is None
    recs, stos, outs = _prior_year_tail(
        2025,
        0,
        warehouse_client=None,
        eng=None,
        recv_fees={},
        stor_fees={},
        out_fees={},
    )
    assert recs == []
    assert stos == []
    assert outs == []
