"""Tests del tracker del pipeline Analysis."""

from __future__ import annotations

from services.finance_analysis_pipeline import (
    STATUS_COMPLETED,
    STATUS_ERROR,
    STATUS_SKIPPED,
    FinanceAnalysisPipelineTracker,
    format_pipeline_step_line,
    refresh_quickbooks_derived_with_tracker,
)


def test_refresh_newcustomer_steps_use_analysis_period_only(monkeypatch) -> None:
    calls: dict[str, frozenset[tuple[int, int]] | set[tuple[int, int]]] = {}

    def _capture(name: str):
        def _fn(periods):
            calls[name] = periods
            return 1

        return _fn

    monkeypatch.setattr(
        "services.finance_quickbooks_analytics.refresh_quickbooks_analytics",
        lambda **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.save_customer_analytics_long",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.build_customer_analytics_long_from_quickbooks",
        lambda **kwargs: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.save_customer_bl_analytics_long",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.build_customer_bl_analytics_long_from_quickbooks",
        lambda **kwargs: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.save_commercial_ytd_long",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.build_commercial_ytd_long_from_quickbooks",
        lambda **kwargs: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.refresh_newcustomer_by_bdm_for_periods",
        _capture("by_bdm"),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.refresh_newcustomer_summary_for_periods",
        _capture("summary"),
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_bl_distribution.refresh_newcustomer_bl_distribution_for_periods",
        _capture("bl_distribution"),
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.refresh_customer_inactive_bl_snapshot_for_periods",
        _capture("inactive"),
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_source.is_newcustomer_manual_source",
        lambda **kwargs: False,
    )

    tracker = FinanceAnalysisPipelineTracker(
        period_label="Jun 2026",
        log_to_database=False,
    )
    refresh_quickbooks_derived_with_tracker(
        tracker,
        affected_periods={(2026, 2), (2026, 3), (2026, 4), (2026, 5), (2026, 6)},
        analysis_period=(2026, 6),
        from_scratch=True,
    )

    expected = frozenset({(2026, 6)})
    assert calls["by_bdm"] == expected
    assert calls["summary"] == expected
    assert calls["bl_distribution"] == expected
    assert calls["inactive"] == expected


def test_refresh_newcustomer_runs_for_analysis_month_when_manual_source(
    monkeypatch,
) -> None:
    """Carga manual no debe impedir recalcular el mes de Analysis desde QuickBooks."""
    calls: dict[str, frozenset[tuple[int, int]] | set[tuple[int, int]]] = {}

    def _capture(name: str):
        def _fn(periods):
            calls[name] = periods
            return 1

        return _fn

    monkeypatch.setattr(
        "services.finance_quickbooks_analytics.refresh_quickbooks_analytics",
        lambda **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.refresh_customer_analytics_for_periods",
        lambda periods, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.refresh_customer_bl_analytics_for_periods",
        lambda periods, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.refresh_commercial_ytd_for_periods",
        lambda periods, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.refresh_newcustomer_by_bdm_for_periods",
        _capture("by_bdm"),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.refresh_newcustomer_summary_for_periods",
        _capture("summary"),
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_bl_distribution.refresh_newcustomer_bl_distribution_for_periods",
        _capture("bl_distribution"),
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.refresh_customer_inactive_bl_snapshot_for_periods",
        _capture("inactive"),
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_source.is_newcustomer_manual_source",
        lambda **kwargs: True,
    )

    tracker = FinanceAnalysisPipelineTracker(
        period_label="Jun 2026",
        log_to_database=False,
    )
    refresh_quickbooks_derived_with_tracker(
        tracker,
        affected_periods={(2026, 6)},
        analysis_period=(2026, 6),
        from_scratch=False,
    )

    expected = frozenset({(2026, 6)})
    assert calls["by_bdm"] == expected
    assert calls["summary"] == expected
    assert calls["bl_distribution"] == expected

    for step_key in (
        "quickbooks_newcustomer_by_bdm",
        "quickbooks_newcustomer_summary_by_bdm",
        "quickbooks_newcustomer_bl_distribution",
    ):
        step = next(s for s in tracker.steps if s.key == step_key)
        assert step.status == STATUS_COMPLETED
        assert step.status != STATUS_SKIPPED


def test_tracker_complete_and_format_line() -> None:
    lines: list[str] = []
    tracker = FinanceAnalysisPipelineTracker(
        period_label="Jun 2026",
        log_to_database=False,
        on_line=lines.append,
    )
    tracker.start("consolidate")
    tracker.complete("consolidate", rows=120)

    step = tracker.steps[0]
    assert step.status == STATUS_COMPLETED
    assert step.rows_upserted == 120
    assert "✅" in format_pipeline_step_line(step)
    assert any("✅" in line for line in lines)


def test_tracker_skip_remaining() -> None:
    tracker = FinanceAnalysisPipelineTracker(
        period_label="Jun 2026",
        log_to_database=False,
    )
    tracker.fail("quickbooks", "connection refused")
    tracker.skip_remaining(
        ("quickbooks_analytics", "quickbooks_customer_analytics"),
        reason="Skipped — quickbooks sync failed",
    )
    analytics_step = next(
        step for step in tracker.steps if step.key == "quickbooks_analytics"
    )
    assert analytics_step.status == STATUS_SKIPPED
    assert analytics_step.error_message == "Skipped — quickbooks sync failed"


def test_finalize_marks_error_when_any_step_failed() -> None:
    tracker = FinanceAnalysisPipelineTracker(
        period_label="Jun 2026",
        log_to_database=False,
    )
    tracker.fail("primus", "timeout")
    tracker.finalize()
    payload = tracker.to_session_payload()
    assert payload["period_label"] == "Jun 2026"
    primus_step = next(step for step in tracker.steps if step.key == "primus")
    assert primus_step.status == STATUS_ERROR
