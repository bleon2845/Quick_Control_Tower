"""Tests for operational overview dashboard helpers."""

from __future__ import annotations

from services.operational_overview_dashboard import (
    _apply_finished_row_highlights,
    _apply_picking_done_highlights,
    _build_section_cards,
    _compute_avg_picking_per_order,
    _normalize_client_filter,
    operational_overview_status_accents,
)
from services.operational_overview_metrics import format_average_hours, parse_duration_text


def test_status_accents_red_green_yellow() -> None:
    accents = operational_overview_status_accents({"A": 10, "B": 5, "C": 7})
    assert accents == {"A": "red", "B": "green", "C": "yellow"}


def test_status_accents_single_status_is_yellow() -> None:
    accents = operational_overview_status_accents({"NEW": 3})
    assert accents == {"NEW": "yellow"}


def test_despatched_card_accent_is_green() -> None:
    rows = [
        {
            "status": "DESPATCHED",
            "orderNumber": "1",
            "qtyUnits": 1,
            "qtySku": 1,
            "priority": "Priority 3",
        }
    ]
    cards = _build_section_cards(rows, ("DESPATCHED",))
    assert cards[0]["accent"] == "green"
    assert cards[0]["priorityBreakdown"]["priority3"] == 1


def test_finished_row_highlights_missing_picking_times() -> None:
    rows = _apply_finished_row_highlights(
        [
            {"pickingStartTime": None, "pickingFinishTime": "2026-07-10 10:00", "pickingUser": "ALL"},
            {"pickingStartTime": "2026-07-10 09:00", "pickingFinishTime": None, "pickingUser": "RTAMAYO"},
            {"pickingStartTime": "2026-07-10 09:00", "pickingFinishTime": "2026-07-10 10:00", "pickingUser": None},
        ]
    )
    assert rows[0]["highlightMissingPickingStart"] is True
    assert rows[0]["highlightMissingPickingFinish"] is False
    assert rows[0]["highlightInvalidPickingUser"] is True
    assert rows[1]["highlightMissingPickingStart"] is False
    assert rows[1]["highlightMissingPickingFinish"] is True
    assert rows[1]["highlightInvalidPickingUser"] is False
    assert rows[2]["highlightInvalidPickingUser"] is True


def test_picking_done_highlights_skip_orders_still_in_picking() -> None:
    rows = _apply_picking_done_highlights(
        [
            {
                "status": "AWAITINGPICKING",
                "pickingStartTime": None,
                "pickingFinishTime": None,
                "pickingUser": "ALL",
            },
            {
                "status": "PACKED",
                "pickingStartTime": None,
                "pickingFinishTime": "2026-11-03 10:00",
                "pickingUser": "ALL",
            },
            {
                "status": "PICKED",
                "pickingStartTime": "2026-11-03 09:00",
                "pickingFinishTime": "2026-11-03 10:00",
                "pickingUser": "RTAMAYO",
            },
            {
                "status": "AWAITINGPICKING",
                "pickingStartTime": None,
                "pickingFinishTime": None,
                "pickingUser": "RTAMAYO",
            },
        ]
    )
    assert rows[0]["highlightMissingPickingStart"] is True
    assert rows[0]["highlightMissingPickingFinish"] is True
    assert rows[0]["highlightInvalidPickingUser"] is True
    assert rows[1]["highlightMissingPickingStart"] is True
    assert rows[1]["highlightMissingPickingFinish"] is False
    assert rows[1]["highlightInvalidPickingUser"] is True
    assert rows[2]["highlightMissingPickingStart"] is False
    assert rows[2]["highlightInvalidPickingUser"] is False
    assert "highlightInvalidPickingUser" not in rows[3]


def test_compute_avg_picking_per_order_distinct_orders() -> None:
    rows = [
        {"orderNumber": "A1", "pickingTime": "01:00:00"},
        {"orderNumber": "A1", "pickingTime": "01:00:00"},
        {"orderNumber": "A2", "pickingTime": "03:00:00"},
    ]
    assert _compute_avg_picking_per_order(rows) == "02:00:00"


def test_normalize_client_filter() -> None:
    assert _normalize_client_filter(None) is None
    assert _normalize_client_filter("All") is None
    assert _normalize_client_filter("  ACME ") == "ACME"
    assert _normalize_client_filter("  acme ") == "ACME"


def test_format_average_hours_prefix() -> None:
    assert format_average_hours(2.5) == "Ø 02:30:00"
    assert parse_duration_text("Ø 02:30:00".replace("Ø ", "")) == 2.5
