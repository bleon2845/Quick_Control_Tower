"""Tests for finance closed-month helpers."""

from __future__ import annotations

import pytest

from services.finance_closed_month import _validate_period


def test_validate_period_accepts_analysis_month() -> None:
    assert _validate_period(2026, 9) == (2026, 9)


def test_validate_period_rejects_invalid_month() -> None:
    with pytest.raises(ValueError, match="month"):
        _validate_period(2026, 13)
