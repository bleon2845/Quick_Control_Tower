"""Tests for finance closed-month helpers."""

from __future__ import annotations

from datetime import date

import pytest

from services.finance_closed_month import _validate_period, next_calendar_month, open_finance_month


def test_validate_period_accepts_analysis_month() -> None:
    assert _validate_period(2026, 9) == (2026, 9)


def test_validate_period_rejects_invalid_month() -> None:
    with pytest.raises(ValueError, match="month"):
        _validate_period(2026, 13)


def test_next_calendar_month_rolls_year() -> None:
    assert next_calendar_month(2026, 12) == (2027, 1)
    assert next_calendar_month(2026, 9) == (2026, 10)


def test_open_finance_month_is_next_after_latest_closed(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.finance_closed_month.list_closed_finance_months",
        lambda eng=None: [{"year": 2026, "month": 8}, {"year": 2026, "month": 9}],
    )
    assert open_finance_month(today=date(2026, 9, 22)) == (2026, 10)


def test_open_finance_month_falls_back_to_calendar(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.finance_closed_month.list_closed_finance_months",
        lambda eng=None: [],
    )
    assert open_finance_month(today=date(2026, 9, 22)) == (2026, 9)
