import pytest
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from services.finance_general_tariff import (
    TariffFileError,
    apply_receiving,
    booked_day,
    parse_tariff_file,
    week_label,
    weeks_overlapping_month,
)

ROOT = Path(__file__).resolve().parents[1]
TAXES = ROOT / "data" / "Taxes.xlsx"


def test_weeks_run_monday_to_sunday():
    weeks = weeks_overlapping_month(2026, 11)
    assert weeks[0] == (date(2026, 10, 26), date(2026, 11, 1))
    assert weeks[1] == (date(2026, 11, 2), date(2026, 11, 8))
    assert weeks[-1] == (date(2026, 11, 30), date(2026, 12, 6))
    for start, end in weeks:
        assert start.weekday() == 0
        assert end.weekday() == 6
        assert (end - start).days == 6


def test_week_label_matches_the_tariff_heading():
    assert week_label(date(2026, 9, 1), date(2026, 9, 7)) == "09 - 01 A 09-07"


def test_taxes_workbook_keeps_unit_fees_and_skips_totals():
    rows = parse_tariff_file(TAXES.read_bytes(), TAXES.name)
    by_item = {row["item_name"]: row for row in rows}
    assert by_item["Loading / Unloading Container 20' - Pallet"]["fee"] == 300
    assert by_item["Loading / Unloading Container 20' - Pallet"]["service"] == "RECEIVING"
    assert by_item["Order Fullfilment Primer Picking B2C - Unit"]["fee"] == 3
    assert by_item["Label"]["fee"] == Decimal("0.5")
    assert not any(row["item_name"].lower().startswith("total ") for row in rows)


def test_csv_tariff_fills_service_down_the_file():
    content = "Service,Item,Fee\nRECEIVING,Pallet In,15\n,Box In,2\n".encode()
    rows = parse_tariff_file(content, "tarifas.csv")
    assert rows[1]["service"] == "RECEIVING"
    assert rows[1]["fee"] == 2


def test_landers_containers_and_boxes_follow_the_booked_week():
    items = [
        _item("RECEIVING", "Loading / Unloading Container 20' - Floor", 400),
        _item("RECEIVING", "Loading / Unloading Container 40' - Floor", 500),
        _item("RECEIVING", "Loading / Unloading Container 20' - Pallet", 300),
        _item("RECEIVING", "Box In (up to 24x24x24inches) - Receiving", 2),
    ]
    ranges = weeks_overlapping_month(2026, 7)
    for item in items:
        item["weeks"] = [
            {"quantity": None, "orders": None, "monthly": None} for _ in ranges
        ]
    apply_receiving(
        items,
        ranges,
        [
            {
                "container_size": "20",
                "package_count": 533,
                "booked": datetime(2026, 7, 18, 1, 23, tzinfo=timezone.utc),
            },
            {
                "container_size": "40",
                "package_count": 720,
                "booked": datetime(2026, 7, 18, 1, 23, tzinfo=timezone.utc),
            },
            {
                "container_size": "40",
                "package_count": 533,
                "booked": datetime(2026, 7, 24, 20, 27, tzinfo=timezone.utc),
            },
        ],
    )
    july_18 = booked_day(datetime(2026, 7, 18, 1, 23, tzinfo=timezone.utc))
    first = next(index for index, (start, end) in enumerate(ranges) if start <= july_18 <= end)
    later = first + 1
    assert items[0]["weeks"][first]["quantity"] == 1
    assert items[0]["weeks"][first]["monthly"] == 400
    assert items[1]["weeks"][first]["quantity"] == 1
    assert items[1]["weeks"][later]["quantity"] == 1
    assert items[2]["weeks"][first]["quantity"] is None
    assert items[3]["weeks"][first]["quantity"] == 1253
    assert items[3]["weeks"][later]["quantity"] == 533


def _item(service: str, name: str, fee: int) -> dict:
    return {"service": service, "item": name, "fee": fee}


def test_csv_without_fee_column_is_rejected():
    with pytest.raises(TariffFileError):
        parse_tariff_file(b"Name,Price\nA,1\n", "tarifas.csv")
