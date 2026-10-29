"""Outbound daily KPI snapshots: period, clients, and scheduler gating."""

from __future__ import annotations

from datetime import datetime, timezone

from api.app.services.kpi.common import KpiFilterParams
from api.app.services.kpi.outbound_snapshot_service import (
    allow_live_outbound_rebuild,
    default_outbound_snapshot_params,
    is_daily_outbound_snapshot_filter,
    operational_kpi_year_month,
    outbound_snapshot_clients,
)
from services.etl.sync_outbound_dashboard_snapshots import (
    SNAPSHOT_TIMEOUT_S,
    _all_client_written,
    _successful_client_count,
    colombia_day_bounds_utc,
    outbound_dashboard_snapshots_needed,
    snapshot_window_conflicts,
)


def test_operational_kpi_year_month_uses_colombia_not_utc() -> None:
    # 04:30 UTC on 1 Nov is still 23:30 Colombia on 31 Oct.
    now = datetime(2026, 11, 1, 4, 30, tzinfo=timezone.utc)
    year, month = operational_kpi_year_month(now)
    assert year == "2026"
    assert month == "October"


def test_operational_kpi_year_month_after_colombia_midnight() -> None:
    now = datetime(2026, 11, 1, 5, 0, tzinfo=timezone.utc)
    year, month = operational_kpi_year_month(now)
    assert year == "2026"
    assert month == "November"


def test_outbound_snapshot_clients_default_order(monkeypatch) -> None:
    monkeypatch.delenv("QCT_OUTBOUND_SNAPSHOT_CLIENTS", raising=False)
    assert outbound_snapshot_clients() == ["All", "BENECASA", "LANDERS", "SALONIN"]


def test_outbound_snapshot_clients_env_always_includes_all(monkeypatch) -> None:
    monkeypatch.setenv("QCT_OUTBOUND_SNAPSHOT_CLIENTS", "landers,benecasa")
    assert outbound_snapshot_clients() == ["All", "LANDERS", "BENECASA"]


def test_default_params_match_ui_month(monkeypatch) -> None:
    monkeypatch.delenv("QCT_OUTBOUND_SNAPSHOT_CLIENTS", raising=False)
    now = datetime(2026, 10, 28, 16, 0, tzinfo=timezone.utc)
    params = default_outbound_snapshot_params(now)
    assert [row.client for row in params] == ["All", "BENECASA", "LANDERS", "SALONIN"]
    assert all(row.year == "2026" and row.month == "October" for row in params)


def test_all_never_live_rebuilds() -> None:
    now = datetime(2026, 10, 28, 16, 0, tzinfo=timezone.utc)
    params = KpiFilterParams(year="2026", month="October", client="All")
    assert is_daily_outbound_snapshot_filter(params, now)
    assert allow_live_outbound_rebuild(params, now) is False


def test_snapshotted_client_default_month_not_live() -> None:
    params = KpiFilterParams(year="2026", month="October", client="BENECASA")
    now = datetime(2026, 10, 28, 16, 0, tzinfo=timezone.utc)
    assert is_daily_outbound_snapshot_filter(params, now)
    assert not allow_live_outbound_rebuild(params, now)


def test_other_client_or_month_can_live() -> None:
    now = datetime(2026, 10, 28, 16, 0, tzinfo=timezone.utc)
    other_client = KpiFilterParams(year="2026", month="October", client="KERAMER")
    other_month = KpiFilterParams(year="2026", month="September", client="BENECASA")
    assert allow_live_outbound_rebuild(other_client, now)
    assert allow_live_outbound_rebuild(other_month, now)


def test_colombia_day_bounds_offset() -> None:
    now = datetime(2026, 10, 28, 16, 0, tzinfo=timezone.utc)
    start, end = colombia_day_bounds_utc(now)
    assert start == datetime(2026, 10, 28, 5, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 10, 29, 5, 0, tzinfo=timezone.utc)


def test_snapshot_defers_near_asn() -> None:
    now = datetime(2026, 10, 28, 12, 22, tzinfo=timezone.utc)
    assert snapshot_window_conflicts(now) == "asn"


def test_snapshot_fits_after_first_orders() -> None:
    now = datetime(2026, 10, 28, 11, 10, tzinfo=timezone.utc)
    assert snapshot_window_conflicts(now) is None
    assert now.timestamp() + SNAPSHOT_TIMEOUT_S < datetime(
        2026, 10, 28, 12, 0, tzinfo=timezone.utc
    ).timestamp()


def test_snapshot_fits_at_five_past_hour() -> None:
    now = datetime(2026, 10, 28, 11, 5, tzinfo=timezone.utc)
    assert snapshot_window_conflicts(now) is None


def test_snapshot_defers_before_next_orders_hour() -> None:
    now = datetime(2026, 10, 28, 11, 50, tzinfo=timezone.utc)
    assert snapshot_window_conflicts(now) == "orders"


def test_needed_waits_for_first_orders(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.pipeline_success_on_colombia_day",
        lambda pipeline, now=None: False,
    )
    should, reason = outbound_dashboard_snapshots_needed(
        now=datetime(2026, 10, 28, 11, 10, tzinfo=timezone.utc)
    )
    assert should is False
    assert reason == "waiting_first_orders"


def test_needed_skips_when_already_success(monkeypatch) -> None:
    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.pipeline_success_on_colombia_day",
        lambda pipeline, now=None: True,
    )
    should, reason = outbound_dashboard_snapshots_needed(
        now=datetime(2026, 10, 28, 12, 10, tzinfo=timezone.utc)
    )
    assert should is False
    assert reason == "already_success_today"


def test_needed_ready_after_first_orders(monkeypatch) -> None:
    def fake_success(pipeline: str, now=None) -> bool:
        return pipeline == "mintsoft_orders"

    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.pipeline_success_on_colombia_day",
        fake_success,
    )
    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.pipeline_currently_running",
        lambda pipeline, now=None, **kwargs: False,
    )
    should, reason = outbound_dashboard_snapshots_needed(
        now=datetime(2026, 10, 28, 11, 5, tzinfo=timezone.utc)
    )
    assert should is True
    assert reason == "first_orders_ready"


def test_needed_defers_when_orders_still_running(monkeypatch) -> None:
    def fake_success(pipeline: str, now=None) -> bool:
        return pipeline == "mintsoft_orders"

    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.pipeline_success_on_colombia_day",
        fake_success,
    )

    def fake_running(pipeline: str, now=None, **kwargs) -> bool:
        return pipeline == "mintsoft_orders"

    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.pipeline_currently_running",
        fake_running,
    )
    should, reason = outbound_dashboard_snapshots_needed(
        now=datetime(2026, 10, 28, 11, 5, tzinfo=timezone.utc)
    )
    assert should is False
    assert reason == "defer_orders_running"


def test_run_sync_requires_all_view(monkeypatch) -> None:
    from services.etl.sync_outbound_dashboard_snapshots import run_sync

    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.begin_etl_sync",
        lambda *args, **kwargs: None,
    )
    finished: list[str] = []

    def fake_finish(pipeline, *, status, **kwargs):
        finished.append(status)

    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.finish_etl_sync",
        fake_finish,
    )
    monkeypatch.setattr(
        "api.app.services.kpi.outbound_snapshot_service.build_all_outbound_snapshots",
        lambda **kwargs: [
            {"filters": {"client": "BENECASA"}},
            {"error": "oom", "filters": {"client": "All"}},
        ],
    )
    try:
        run_sync(triggered_by="test")
        raise AssertionError("expected RuntimeError")
    except RuntimeError as exc:
        assert "All snapshot" in str(exc)
    assert finished == ["error"]


def test_run_sync_success_when_all_written(monkeypatch) -> None:
    from services.etl.sync_outbound_dashboard_snapshots import run_sync

    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.begin_etl_sync",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "services.etl.sync_outbound_dashboard_snapshots.finish_etl_sync",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "api.app.services.kpi.outbound_snapshot_service.build_all_outbound_snapshots",
        lambda **kwargs: [
            {"filters": {"client": "BENECASA"}},
            {"filters": {"client": "All"}},
        ],
    )
    assert run_sync(triggered_by="test") == 2


def test_successful_counts() -> None:
    results = [
        {"filters": {"client": "BENECASA"}},
        {"filters": {"client": "All"}},
        {"error": "boom", "filters": {"client": "LANDERS"}},
    ]
    assert _successful_client_count(results) == 2
    assert _all_client_written(results) is True
    assert _all_client_written([{"filters": {"client": "BENECASA"}}]) is False
