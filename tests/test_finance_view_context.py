"""Tests for finance view context helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest

from services.finance_view_context import (
    get_finance_refresh_token,
    load_last_analysis_period,
    resolve_default_analysis_period,
)


class _FakeConnection:
    def __init__(self, *, scalar_results: list[Any] | None = None, rows: list[dict] | None = None):
        self._scalar_results = list(scalar_results or [])
        self._rows = list(rows or [])

    def execute(self, _sql, _params=None):
        return self

    def scalar(self):
        if self._scalar_results:
            return self._scalar_results.pop(0)
        return None

    def mappings(self):
        return self

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return self._rows

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class _FakeEngine:
    def __init__(self, conn: _FakeConnection):
        self._conn = conn

    def connect(self):
        return self._conn


def test_load_last_analysis_period_returns_latest_quickapp_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = _FakeConnection(rows=[{"year_val": 2026, "month_val": 5}])
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    assert load_last_analysis_period() == (2026, 5)


def test_load_last_analysis_period_returns_none_when_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = _FakeConnection(rows=[])
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    assert load_last_analysis_period() is None


def test_resolve_default_analysis_period_prefers_last_analysis_over_calendar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    month_options = [
        (2026, 6, "June 2026"),
        (2026, 5, "May 2026"),
    ]
    conn = _FakeConnection(rows=[{"year_val": 2026, "month_val": 5}])
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )
    monkeypatch.setattr(
        "services.finance_view_context._period_has_source_rows",
        lambda *_args, **_kwargs: False,
    )

    label = resolve_default_analysis_period(month_options, selected_label=None)

    assert label == "May 2026"


def test_resolve_default_analysis_period_keeps_valid_session_selection() -> None:
    month_options = [
        (2026, 6, "June 2026"),
        (2026, 5, "May 2026"),
    ]

    label = resolve_default_analysis_period(
        month_options,
        selected_label="June 2026",
    )

    assert label == "June 2026"


def test_get_finance_refresh_token_changes_when_synced_at_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stamp_a = datetime(2026, 6, 10, 14, 32, tzinfo=timezone.utc)
    stamp_b = datetime(2026, 6, 11, 8, 0, tzinfo=timezone.utc)

    def _load_meta(*, eng=None):
        del eng
        return {
            "quickbooks": {"row_count": 100, "synced_at": stamp_a},
            "primus": {"row_count": 50, "synced_at": stamp_a},
        }

    conn = _FakeConnection(scalar_results=["2026-06-10T14:32:00+00:00", ""])
    monkeypatch.setattr("services.finance_view_context.load_finance_snapshot_meta", _load_meta)
    monkeypatch.setattr(
        "services.finance_view_context.engine",
        _FakeEngine(conn),
    )

    token_a = get_finance_refresh_token()

    def _load_meta_b(*, eng=None):
        del eng
        return {
            "quickbooks": {"row_count": 120, "synced_at": stamp_b},
            "primus": {"row_count": 50, "synced_at": stamp_a},
        }

    monkeypatch.setattr("services.finance_view_context.load_finance_snapshot_meta", _load_meta_b)
    token_b = get_finance_refresh_token()

    assert token_a != token_b
    assert "sync:" in token_a
