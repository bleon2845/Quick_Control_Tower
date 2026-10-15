"""Aisle occupancy percentages from the location catalog and billing lines."""

from services.warehouse_storage_occupancy import build_occupancy_report


def test_occupancy_report_splits_levels_and_clients() -> None:
    report = build_occupancy_report(
        ["A-01-A1", "A-01-A2", "A-01-B1", "A-02-A1", "B-03-A1-TNS-07", "PISO"],
        [
            {
                "code": "A-01-A1",
                "client": "ACME",
                "sku": "SKU-1",
                "description": "Caja",
                "quantity": 4,
            },
            {
                "code": "A-01-A1",
                "client": "ACME",
                "sku": "SKU-2",
                "description": "Otra",
                "quantity": 1,
            },
            {
                "code": "a-02-a1",
                "client": "NORTH",
                "sku": "SKU-9",
                "description": "Pallet",
                "quantity": 2,
            },
        ],
        "2026-10-14",
    )

    assert report["etlDate"] == "2026-10-14"
    assert report["occupiedCount"] == 2
    aisle = report["aisles"][0]
    assert aisle["id"] == "A"
    assert aisle["locations"] == 4
    assert aisle["occupied"] == 2
    assert aisle["occupancyPct"] == 50.0
    assert aisle["levels"] == [
        {"level": "A", "locations": 3, "occupied": 2, "pct": 66.7},
        {"level": "B", "locations": 1, "occupied": 0, "pct": 0.0},
    ]
    assert aisle["clients"] == [
        {"client": "ACME", "locations": 1, "pct": 50.0},
        {"client": "NORTH", "locations": 1, "pct": 50.0},
    ]
    assert report["slots"][0]["code"] == "A-01-A1"
    assert len(report["slots"][0]["lines"]) == 2
