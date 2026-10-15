"""Rack aisle summary for the Storage layout. No database and no Mintsoft call."""

from datetime import datetime, timezone

from services.warehouse_location_store import parse_mintsoft_time, summarize_rack_aisles


def test_summarize_rack_aisles_orders_single_letters_before_double() -> None:
    aisles = summarize_rack_aisles(
        [
            "AA-01-A1",
            "AA-02-B2",
            "B-03-A1-TNS-07",
            "PISO",
            "A-01-A2",
            "A-01-A1",
            "A-13-H2",
            "M-01-A3",
            "M-20-G1",
        ]
    )
    assert [aisle["id"] for aisle in aisles] == ["A", "M", "AA"]
    aisle_a = aisles[0]
    assert aisle_a["columns"] == 13
    assert aisle_a["levels"] == ["A1", "A2", "H2"]
    assert aisle_a["locationCount"] == 3
    aisle_m = aisles[1]
    assert aisle_m["columns"] == 20
    assert aisle_m["levels"] == ["A3", "G1"]


def test_parse_mintsoft_time_truncates_extra_fraction_digits() -> None:
    parsed = parse_mintsoft_time("2026-08-26T04:29:29.3370772")
    assert parsed == datetime(2026, 8, 26, 4, 29, 29, 337077, tzinfo=timezone.utc)
