"""Tests del tracker del pipeline Analysis."""

from __future__ import annotations

from services.finance_analysis_pipeline import (
    STATUS_COMPLETED,
    STATUS_ERROR,
    STATUS_SKIPPED,
    FinanceAnalysisPipelineTracker,
    format_pipeline_step_line,
)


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
