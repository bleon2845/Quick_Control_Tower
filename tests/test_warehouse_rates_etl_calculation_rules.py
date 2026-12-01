"""Reglas de ocupación, tablero horario, avance de tarifas y duración de ETL."""

from datetime import datetime, timedelta, timezone

from qct.modules.rates.api import progress_payload, progress_percent
from qct.modules.warehouse.api import (
    board_totals,
    catalog_rack_count,
    dominant_client,
    multi_sku_count,
    must_ship_not_started_flag,
    peak_hour,
    rank_clients,
    warehouse_occupancy,
)
from services.etl.sync_run_log import duration_seconds, serialize_etl_run, with_duration
from services.operational_overview_report_image import board_totals as email_board_totals
from services.warehouse_storage_occupancy import build_occupancy_report


def _cell(count: int, delta: int | None) -> dict:
    return {
        "tiers": [
            {
                "key": "Priority 1",
                "count": count,
                "stages": [
                    {
                        "stage": "unprocessed",
                        "count": count,
                        "syncDelta": delta,
                        "statuses": [],
                    }
                ],
            }
        ]
    }


def test_wh_01_and_wh_02_use_catalog_racks() -> None:
    racks = [f"A-{index:02d}-A1" for index in range(1, 81)]
    names = racks + [f"PISO-{index}" for index in range(20)]
    billing = [
        {"code": code, "client": "Alfa", "sku": "SKU", "description": "Caja", "quantity": 1}
        for code in racks[:40]
    ]
    assert len(names) == 100
    assert catalog_rack_count(names) == 80
    assert warehouse_occupancy(80, 40) == {"occupancyPct": 50.0, "freeCount": 40, "rackCount": 80}
    report = build_occupancy_report(names, billing, "2026-11-01")
    assert report["occupiedCount"] == 40
    assert report["rackCount"] == 80
    assert report["occupancyPct"] == 50.0
    assert report["freeCount"] == 40


def test_wh_03_counts_distinct_skus() -> None:
    slots = [
        {"lines": [{"sku": "A"}, {"sku": "B"}]},
        {"lines": [{"sku": "A"}, {"sku": "A"}]},
    ]
    assert multi_sku_count(slots) == 1


def test_wh_04_counts_a_client_once_across_aisles() -> None:
    slots = [
        {"code": "A-01-A1", "lines": [{"client": "Alfa"}]},
        {"code": "B-01-A1", "lines": [{"client": "Alfa"}]},
        {"code": "A-02-A1", "lines": [{"client": "Beta"}]},
    ]
    ranked = rank_clients(slots)
    assert len(ranked) == 2
    assert ranked[0] == {"client": "Alfa", "locations": 2}


def test_wh_05_keeps_the_first_client_on_a_tie() -> None:
    assert dominant_client([{"client": "Alfa", "quantity": 5}, {"client": "Beta", "quantity": 4}]) == "Alfa"
    assert dominant_client([{"client": "Alfa", "quantity": 4}, {"client": "Beta", "quantity": 4}]) == "Alfa"


def test_wh_06_ignores_future_hours_and_zeros() -> None:
    peak = peak_hour(
        [
            {"label": "02:00", "value": 2, "isFuture": False},
            {"label": "09:00", "value": 9, "isFuture": False},
            {"label": "04:00", "value": 4, "isFuture": False},
            {"label": "12:00", "value": 12, "isFuture": True},
            {"label": "01:00", "value": 0, "isFuture": False},
        ]
    )
    assert peak == {"label": "09", "value": 9}


def test_wh_07_board_total_is_the_email_function() -> None:
    assert email_board_totals is board_totals
    present = board_totals([_cell(2, 2), _cell(1, 1)])
    assert present["cells"][0]["count"] == 3
    assert present["cells"][0]["syncDelta"] == 3
    missing = board_totals([_cell(2, 2), _cell(1, None)])
    assert missing["cells"][0]["syncDelta"] is None
    assert email_board_totals([_cell(2, 2), _cell(1, 1)])["cells"][0]["syncDelta"] == 3


def test_wh_08_flag_follows_the_count() -> None:
    assert must_ship_not_started_flag(1) is True
    assert must_ship_not_started_flag(0) is False


def test_rat_01_caps_the_percent() -> None:
    assert progress_percent(1, 4) == 25
    assert progress_percent(0, 0) == 0
    assert progress_percent(5, 4) == 100


def test_oth_01_duration_is_empty_when_negative() -> None:
    start = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)
    finished = start + timedelta(minutes=90)
    assert duration_seconds(start, finished) == 5400
    assert duration_seconds(finished, start) is None
    assert duration_seconds(start, None) is None


def test_occupancy_contract_keeps_the_current_fields() -> None:
    report = build_occupancy_report(
        ["A-01-A1", "A-01-A2", "PISO"],
        [
            {"code": "A-01-A1", "client": "Alfa", "sku": "SKU-1", "description": "Caja", "quantity": 4},
            {"code": "A-01-A1", "client": "Alfa", "sku": "SKU-2", "description": "Otra", "quantity": 1},
        ],
        "2026-11-01",
    )
    assert report["etlDate"] == "2026-11-01"
    assert report["occupiedCount"] == 1
    assert report["aisles"][0]["id"] == "A"
    assert report["aisles"][0]["locations"] == 2
    assert report["aisles"][0]["occupied"] == 1
    assert report["aisles"][0]["occupancyPct"] == 50.0
    line = report["slots"][0]["lines"][0]
    assert line == {"client": "Alfa", "sku": "SKU-1", "description": "Caja", "quantity": 4.0}
    assert report["slots"][0]["dominantClient"] == "Alfa"
    assert set(report) >= {"etlDate", "occupiedCount", "aisles", "slots", "occupancyPct", "freeCount", "rackCount"}


def test_rates_contract_keeps_done_and_total() -> None:
    payload = progress_payload(1, 4)
    assert payload["done"] == 1
    assert payload["total"] == 4
    assert payload["pct"] == 25
    with_message = progress_payload(1, 4, "Preparando")
    assert with_message["message"] == "Preparando"
    assert with_message["done"] == 1
    assert with_message["total"] == 4


def test_etl_contract_adds_duration_without_renaming_timestamps() -> None:
    raw = {
        "id": 9,
        "pipeline": "quickbooks_qbo",
        "started_at": datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc),
        "finished_at": datetime(2026, 11, 1, 7, 30, tzinfo=timezone.utc),
        "status": "success",
        "rows_upserted": 3,
        "error_message": None,
        "triggered_by": "scheduler",
    }
    current = serialize_etl_run(raw)
    assert current == {
        "status": "success",
        "startedAt": "2026-11-01T06:00:00+00:00",
        "finishedAt": "2026-11-01T07:30:00+00:00",
        "rowsUpserted": 3,
        "errorMessage": None,
        "triggeredBy": "scheduler",
        "id": 9,
        "pipeline": "quickbooks_qbo",
    }
    enriched = with_duration(current, raw["started_at"], raw["finished_at"])
    assert enriched["startedAt"] == current["startedAt"]
    assert enriched["finishedAt"] == current["finishedAt"]
    assert enriched["status"] == current["status"]
    assert enriched["durationSeconds"] == 5400
    assert "durationSeconds" not in current
