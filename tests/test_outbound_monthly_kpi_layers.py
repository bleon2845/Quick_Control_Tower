"""Tests for outbound monthly KPI archive/recent calendar logic."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from services.outbound_monthly_kpi_layers import (
    archive_cutoff_exclusive,
    months_to_freeze,
    months_to_refresh_recent,
)


def test_july_2_recent_is_june_and_july() -> None:
    run_at = datetime(2026, 7, 2, 12, 0, tzinfo=timezone.utc)
    assert months_to_refresh_recent(run_at=run_at) == [date(2026, 6, 1), date(2026, 7, 1)]
    assert archive_cutoff_exclusive(run_at=run_at) == date(2026, 6, 1)
    assert months_to_freeze(run_at=run_at) == []


def test_july_10_recent_is_july_only_and_freezes_june() -> None:
    run_at = datetime(2026, 7, 10, 12, 0, tzinfo=timezone.utc)
    assert months_to_refresh_recent(run_at=run_at) == [date(2026, 7, 1)]
    assert archive_cutoff_exclusive(run_at=run_at) == date(2026, 7, 1)
    assert months_to_freeze(run_at=run_at) == [date(2026, 6, 1)]


def test_july_5_still_two_recent_months(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY", "5")
    run_at = datetime(2026, 7, 5, 23, 59, tzinfo=timezone.utc)
    assert months_to_refresh_recent(run_at=run_at) == [date(2026, 6, 1), date(2026, 7, 1)]
    assert months_to_freeze(run_at=run_at) == []


def test_july_6_single_recent_and_freeze_june(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ETL_OUTBOUND_MONTHLY_BOUNDARY_DAY", "5")
    run_at = datetime(2026, 7, 6, 0, 1, tzinfo=timezone.utc)
    assert months_to_refresh_recent(run_at=run_at) == [date(2026, 7, 1)]
    assert months_to_freeze(run_at=run_at) == [date(2026, 6, 1)]
