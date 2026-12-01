import pytest
from datetime import date, datetime, timezone
from decimal import Decimal

from services.finance_fulfillment import format_address, fulfillment_visible_for_client
from services.finance_general_tariff import (
    TariffFileError,
    apply_fulfillment,
    apply_receiving,
    apply_returns,
    booked_day,
    is_return_asn,
    merge_client_items,
    parse_tariff_file,
    render_tariff_csv,
    week_label,
    weeks_overlapping_month,
)

def test_weeks_stay_inside_the_month_and_run_monday_to_sunday():
    october = weeks_overlapping_month(2026, 10)
    assert october[0] == (date(2026, 10, 1), date(2026, 10, 4))
    assert october[1] == (date(2026, 10, 5), date(2026, 10, 11))
    assert october[2] == (date(2026, 10, 12), date(2026, 10, 18))
    assert october[-1] == (date(2026, 10, 26), date(2026, 10, 31))
    november = weeks_overlapping_month(2026, 11)
    assert november[0] == (date(2026, 11, 1), date(2026, 11, 1))
    assert november[1] == (date(2026, 11, 2), date(2026, 11, 8))
    assert november[-1] == (date(2026, 11, 30), date(2026, 11, 30))
    for start, end in october[1:-1]:
        assert start.weekday() == 0
        assert end.weekday() == 6


def test_week_label_matches_the_tariff_heading():
    assert week_label(date(2026, 9, 1), date(2026, 9, 7)) == "09 - 01 A 09-07"


def test_taxes_workbook_keeps_unit_fees_and_skips_totals():
    # data/Taxes.xlsx is gitignored (*.xlsx). Build the same shape in memory for CI.
    from io import BytesIO

    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Summary"
    sheet.append(["Service", "Item", "Fee"])
    sheet.append(["RECEIVING", "Loading / Unloading Container 20' - Pallet", 300])
    sheet.append(["FULLFILMENT", "Order Fullfilment Primer Picking B2C - Unit", 3])
    sheet.append(["FULLFILMENT", "Label", 0.5])
    sheet.append(["FULLFILMENT", "Total Fullfilment", 999])
    buffer = BytesIO()
    book.save(buffer)

    rows = parse_tariff_file(buffer.getvalue(), "Taxes.xlsx")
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
        _item("INBOUND", "Inventory Classification / Unit - Receiving", 1),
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
    assert items[3]["weeks"][first]["quantity"] is None
    assert items[4]["weeks"][first]["quantity"] == 1253
    assert items[4]["weeks"][first]["monthly"] == 1253
    assert items[4]["weeks"][later]["quantity"] == 533


def test_return_asns_fill_receiving_and_inbound_by_goods_type():
    assert is_return_asn("RETORNOS 10/26/2026", "LANDERS")
    assert is_return_asn("Devolucion OAP", "LANDERS")
    assert not is_return_asn("26000070-OI-00011", "LANDERS")
    items = [
        _item("RECEIVING", "Pallet In (up to 48x40x60inches)", 4),
        _item("RECEIVING", "Unit In (up to 24x24x24inches) - returns", 3),
        _item("RECEIVING", "Box In (up to 24x24x24inches) - Returns", 2),
        _item("INBOUND", "Inventory Classification / Unit - Returns", 1),
        _item("INBOUND", "Inventory Classification / Unit - Receiving", 1),
    ]
    ranges = weeks_overlapping_month(2026, 10)
    for item in items:
        item["weeks"] = [{"quantity": None, "orders": None, "monthly": None} for _ in ranges]
    booked = datetime(2026, 10, 13, 15, tzinfo=timezone.utc)
    apply_returns(
        items,
        ranges,
        [
            {
                "client_name": "LANDERS",
                "po_reference": "RETORNOS Shirley 10/13/2026",
                "goods_in_type": "Carton",
                "quantity": 72,
                "units_received": 72,
                "booked": booked,
            },
            {
                "client_name": "LANDERS",
                "po_reference": "RETORNOS / ORD26002012-SO-00011",
                "goods_in_type": "Pallet",
                "quantity": 1,
                "units_received": 235,
                "booked": booked,
            },
            {
                "client_name": "LANDERS",
                "po_reference": "26000070-OI-00011",
                "goods_in_type": "FortyFtContainer",
                "quantity": 1,
                "units_received": 811,
                "booked": booked,
            },
        ],
    )
    week = next(index for index, (start, end) in enumerate(ranges) if start <= booked_day(booked) <= end)
    assert items[0]["weeks"][week]["quantity"] == 1
    assert items[0]["weeks"][week]["monthly"] == 4
    assert items[1]["weeks"][week]["quantity"] == 72
    assert items[1]["weeks"][week]["monthly"] == 216
    assert items[2]["weeks"][week]["quantity"] is None
    assert items[3]["weeks"][week]["quantity"] == 307
    assert items[4]["weeks"][week]["quantity"] is None


def test_b2c_orders_fill_primer_picking_and_extra_item_by_despatch_week():
    items = [
        _item("FULLFILMENT", "Order Fullfilment Primer Picking B2C - Unit", 3),
        _item("FULLFILMENT", "Order Fullfilment Extra Item B2C - Unit", 1),
        _item("FULLFILMENT", "Order Fullfilment Primer Picking B2B - Box", 5),
    ]
    ranges = weeks_overlapping_month(2026, 10)
    for item in items:
        item["weeks"] = [{"quantity": None, "orders": None, "monthly": None} for _ in ranges]
    despatch = datetime(2026, 10, 13, 15, tzinfo=timezone.utc)
    apply_fulfillment(
        items,
        ranges,
        [
            {"order_id": 10, "despatch": despatch, "quantity": 4},
            {"order_id": 10, "despatch": despatch, "quantity": 2},
            {"order_id": 11, "despatch": despatch, "quantity": 1},
            {"order_id": 12, "despatch": datetime(2026, 9, 30, 15, tzinfo=timezone.utc), "quantity": 9},
        ],
    )
    week = next(index for index, (start, end) in enumerate(ranges) if start <= booked_day(despatch) <= end)
    assert items[0]["weeks"][week]["quantity"] == 2
    assert items[0]["weeks"][week]["monthly"] == 6
    assert items[1]["weeks"][week]["quantity"] == 5
    assert items[1]["weeks"][week]["monthly"] == 5
    assert items[2]["weeks"][week]["quantity"] is None


def test_fulfillment_address_and_client_gate():
    assert format_address("7964 NW 66TH ST", None, "MIAMI", "33166", "UNITED STATES") == (
        "7964 NW 66TH ST, MIAMI 33166, UNITED STATES"
    )
    assert fulfillment_visible_for_client("All")
    assert fulfillment_visible_for_client("landers")
    assert not fulfillment_visible_for_client("Keramer")


def _item(service: str, name: str, fee: int) -> dict:
    return {"service": service, "item": name, "fee": fee}


def test_summary_adds_each_client_fee_without_exposing_one_fee():
    landers = _item("RECEIVING", "Box In - Receiving", 2)
    landers["weeks"] = [{"quantity": 10, "orders": None, "monthly": 20}]
    keramer = _item("RECEIVING", "Box In - Receiving", 3)
    keramer["weeks"] = [{"quantity": 4, "orders": None, "monthly": 12}]
    merged = merge_client_items([[landers], [keramer]])
    assert merged[0]["fee"] is None
    assert merged[0]["weeks"][0]["quantity"] == 14
    assert merged[0]["weeks"][0]["monthly"] == 32


def test_template_csv_uses_service_item_and_fee():
    content = render_tariff_csv([{"service": "RECEIVING", "item_name": "Label", "fee": Decimal("0.5")}])
    assert content.decode("utf-8-sig").splitlines() == ["Service,Item,Fee", "RECEIVING,Label,0.5"]


def test_csv_without_fee_column_is_rejected():
    with pytest.raises(TariffFileError):
        parse_tariff_file(b"Name,Price\nA,1\n", "tarifas.csv")
