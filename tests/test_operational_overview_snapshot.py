"""Tests for operational overview snapshot helpers."""

from __future__ import annotations

from services.operational_overview_snapshot import _build_section_payloads, _delta_direction


def test_build_section_payloads_groups_orders_by_section() -> None:
    raw_rows = [
        {"status_name": "NEW", "order_number": "A-1", "qty_units": 2},
        {"status_name": "NEW", "order_number": "A-1", "qty_units": 3},
        {"status_name": "PICKINGSTARTED", "order_number": "B-2", "qty_units": 1},
        {"status_name": "DESPATCHED", "order_number": "C-3", "qty_units": 4},
    ]

    payloads = _build_section_payloads(raw_rows)
    assert payloads["unprocessed"]["orderCount"] == 1
    assert payloads["in_process"]["orderCount"] == 1
    assert payloads["finished"]["orderCount"] == 1
    assert payloads["unprocessed"]["lineCount"] == 2
    assert payloads["unprocessed"]["unitCount"] == 5.0
    assert payloads["unprocessed"]["sharePct"] == 33.33


def test_delta_direction() -> None:
    assert _delta_direction(0) == "flat"
    assert _delta_direction(3) == "up"
    assert _delta_direction(-2) == "down"
