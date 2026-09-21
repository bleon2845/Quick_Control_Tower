"""Lifecycle de etl_sync_run: follow-up de orders_new y cierre de running."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from services.etl.sync_run_log import orders_new_follow_up_needed


def _run(
    *,
    status: str,
    finished_at: datetime | None,
    started_at: datetime | None = None,
) -> dict:
    return {
        "status": status,
        "finished_at": finished_at,
        "started_at": started_at or finished_at,
    }


def test_follow_up_when_orders_ok_and_orders_new_missing() -> None:
    now = datetime(2026, 9, 21, 16, 15, tzinfo=timezone.utc)
    orders = _run(status="success", finished_at=now - timedelta(minutes=15))
    assert orders_new_follow_up_needed(
        latest_orders=orders,
        latest_orders_new=None,
        now=now,
    )


def test_follow_up_skipped_when_orders_new_success_after_orders() -> None:
    now = datetime(2026, 9, 21, 16, 15, tzinfo=timezone.utc)
    orders_finished = now - timedelta(minutes=15)
    orders = _run(status="success", finished_at=orders_finished)
    orders_new = _run(
        status="success",
        finished_at=orders_finished + timedelta(minutes=2),
    )
    assert not orders_new_follow_up_needed(
        latest_orders=orders,
        latest_orders_new=orders_new,
        now=now,
    )


def test_follow_up_when_orders_new_error_after_orders() -> None:
    now = datetime(2026, 9, 21, 16, 15, tzinfo=timezone.utc)
    orders_finished = now - timedelta(minutes=15)
    orders = _run(status="success", finished_at=orders_finished)
    orders_new = _run(
        status="error",
        finished_at=orders_finished + timedelta(minutes=1),
    )
    assert orders_new_follow_up_needed(
        latest_orders=orders,
        latest_orders_new=orders_new,
        now=now,
    )


def test_follow_up_skips_fresh_running_child() -> None:
    now = datetime(2026, 9, 21, 16, 15, tzinfo=timezone.utc)
    orders = _run(status="success", finished_at=now - timedelta(minutes=4))
    orders_new = _run(
        status="running",
        finished_at=None,
        started_at=now - timedelta(minutes=3),
    )
    assert not orders_new_follow_up_needed(
        latest_orders=orders,
        latest_orders_new=orders_new,
        now=now,
        stale_running_seconds=12 * 60,
    )


def test_follow_up_retries_stale_running_child() -> None:
    now = datetime(2026, 9, 21, 16, 15, tzinfo=timezone.utc)
    orders = _run(status="success", finished_at=now - timedelta(minutes=15))
    orders_new = _run(
        status="running",
        finished_at=None,
        started_at=now - timedelta(minutes=14),
    )
    assert orders_new_follow_up_needed(
        latest_orders=orders,
        latest_orders_new=orders_new,
        now=now,
        stale_running_seconds=12 * 60,
    )


def test_follow_up_skipped_when_orders_failed() -> None:
    now = datetime(2026, 9, 21, 16, 15, tzinfo=timezone.utc)
    orders = _run(status="error", finished_at=now - timedelta(minutes=15))
    assert not orders_new_follow_up_needed(
        latest_orders=orders,
        latest_orders_new=None,
        now=now,
    )
