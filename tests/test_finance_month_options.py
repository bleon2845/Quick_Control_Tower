"""Analysis month options include loaded budget months without Close Month."""

from __future__ import annotations

from datetime import date

from services.finance_services_summary import merge_analysis_month_options


def test_merge_includes_future_budget_months_before_close() -> None:
    options = merge_analysis_month_options(
        operational_periods={(2026, 9), (2026, 10)},
        budget_periods={(2026, 10), (2026, 11), (2026, 12)},
        today=date(2026, 11, 6),
    )
    labels = [label for _, _, label in options]
    assert "October 2026" in labels
    assert "November 2026" in labels
    assert "December 2026" in labels


def test_merge_excludes_future_operational_months_without_budget() -> None:
    options = merge_analysis_month_options(
        operational_periods={(2026, 10), (2027, 1)},
        budget_periods={(2026, 10)},
        today=date(2026, 11, 6),
    )
    periods = {(year, month) for year, month, _ in options}
    assert (2026, 10) in periods
    assert (2026, 11) in periods
    assert (2027, 1) not in periods


def test_merge_always_includes_current_calendar_month() -> None:
    options = merge_analysis_month_options(
        operational_periods={(2026, 9)},
        budget_periods=set(),
        today=date(2026, 11, 6),
    )
    periods = {(year, month) for year, month, _ in options}
    assert (2026, 11) in periods
    assert (2026, 9) in periods


def test_warm_periods_include_current_and_future_budget(
    monkeypatch,
) -> None:
    from api.app.services.finance.warm_cache import default_finance_warm_periods

    monkeypatch.setattr(
        "api.app.services.finance.warm_cache.colombia_today",
        lambda: date(2026, 11, 6),
    )
    monkeypatch.setattr(
        "api.app.services.finance.warm_cache.load_budget_periods",
        lambda: [(2026, 12), (2026, 11), (2026, 10), (2026, 9)],
    )
    monkeypatch.setattr(
        "api.app.services.finance.warm_cache.load_last_analysis_period",
        lambda: (2026, 9),
    )

    periods = default_finance_warm_periods()
    assert periods[0] == (2026, 10)
    assert (2026, 11) in periods
    assert (2026, 12) in periods
    assert (2026, 9) in periods
    assert (2026, 10) in periods
