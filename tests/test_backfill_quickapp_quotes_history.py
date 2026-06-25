"""Tests for quickapp_quotes historical backfill script helpers."""

from __future__ import annotations

from scripts.backfill_quickapp_quotes_history import (
    _format_ym,
    _iter_months,
    _parse_ym,
    _previous_month,
)


def test_parse_and_format_ym() -> None:
    assert _parse_ym("2024-03") == (2024, 3)
    assert _format_ym(2024, 3) == "2024-03"


def test_iter_months_crosses_year_boundary() -> None:
    months = list(_iter_months((2025, 11), (2026, 2)))
    assert months == [(2025, 11), (2025, 12), (2026, 1), (2026, 2)]


def test_previous_month() -> None:
    from datetime import date

    assert _previous_month(date(2026, 6, 23)) == (2026, 5)
    assert _previous_month(date(2026, 1, 10)) == (2025, 12)
