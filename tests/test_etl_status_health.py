"""Salud de pipelines ETL: cadencia, franja horaria y serialización de corridas."""

from __future__ import annotations

from datetime import datetime, timezone

from services.etl.etl_status import (
    ACTIVE_ETL_PIPELINES,
    classify_etl_health,
)
from services.etl.sync_run_log import (
    PIPELINE_EASYPOST_WEEKLY_RATES,
    PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS,
    PIPELINE_MINTSOFT_ASN,
    PIPELINE_MINTSOFT_CLIENTS,
    PIPELINE_MINTSOFT_ORDERS,
    PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS,
    PIPELINE_QUICKBOOKS_QBO,
    serialize_etl_run,
)

_ORDERS = next(spec for spec in ACTIVE_ETL_PIPELINES if spec.pipeline == PIPELINE_MINTSOFT_ORDERS)
_ASN = next(spec for spec in ACTIVE_ETL_PIPELINES if spec.pipeline == PIPELINE_MINTSOFT_ASN)
_QBO = next(spec for spec in ACTIVE_ETL_PIPELINES if spec.pipeline == PIPELINE_QUICKBOOKS_QBO)
_CLIENTS = next(spec for spec in ACTIVE_ETL_PIPELINES if spec.pipeline == PIPELINE_MINTSOFT_CLIENTS)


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


def test_active_catalog_omits_paused_easypost() -> None:
    names = {spec.pipeline for spec in ACTIVE_ETL_PIPELINES}
    assert PIPELINE_EASYPOST_WEEKLY_RATES not in names
    assert PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS in names
    assert PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS in names
    assert len(ACTIVE_ETL_PIPELINES) == 14
    snapshots = next(
        spec for spec in ACTIVE_ETL_PIPELINES if spec.pipeline == PIPELINE_FINANCE_DASHBOARD_SNAPSHOTS
    )
    assert snapshots.slots_utc == ((10, 20),)
    outbound_views = next(
        spec for spec in ACTIVE_ETL_PIPELINES if spec.pipeline == PIPELINE_OUTBOUND_DASHBOARD_SNAPSHOTS
    )
    assert outbound_views.slots_utc == ((11, 0),)


def test_never_run_and_error() -> None:
    now = datetime(2026, 10, 8, 16, 0, tzinfo=timezone.utc)
    assert classify_etl_health(None, _QBO, now=now) == "never_run"
    failed = _run(status="error", finished_at=now)
    assert classify_etl_health(failed, _QBO, now=now) == "error"


def test_daily_ok_until_second_missed_slot() -> None:
    finished = datetime(2026, 10, 6, 6, 10, tzinfo=timezone.utc)
    success = _run(status="success", finished_at=finished)
    same_afternoon = datetime(2026, 10, 6, 18, 0, tzinfo=timezone.utc)
    next_morning = datetime(2026, 10, 7, 6, 0, tzinfo=timezone.utc)
    second_slot = datetime(2026, 10, 8, 6, 0, tzinfo=timezone.utc)
    assert classify_etl_health(success, _QBO, now=same_afternoon) == "ok"
    assert classify_etl_health(success, _QBO, now=next_morning) == "ok"
    assert classify_etl_health(success, _QBO, now=second_slot) == "stale"


def test_orders_quiet_window_is_not_stale() -> None:
    finished = datetime(2026, 10, 8, 23, 5, tzinfo=timezone.utc)
    success = _run(status="success", finished_at=finished)
    before_window = datetime(2026, 10, 9, 10, 30, tzinfo=timezone.utc)
    first_slot = datetime(2026, 10, 9, 11, 30, tzinfo=timezone.utc)
    second_slot = datetime(2026, 10, 9, 12, 0, tzinfo=timezone.utc)
    assert classify_etl_health(success, _ORDERS, now=before_window) == "ok"
    assert classify_etl_health(success, _ORDERS, now=first_slot) == "ok"
    assert classify_etl_health(success, _ORDERS, now=second_slot) == "stale"


def test_orders_daytime_tolerates_one_missed_hour() -> None:
    finished = datetime(2026, 10, 8, 15, 2, tzinfo=timezone.utc)
    success = _run(status="success", finished_at=finished)
    one_hour = datetime(2026, 10, 8, 16, 30, tzinfo=timezone.utc)
    two_hours = datetime(2026, 10, 8, 17, 0, tzinfo=timezone.utc)
    assert classify_etl_health(success, _ORDERS, now=one_hour) == "ok"
    assert classify_etl_health(success, _ORDERS, now=two_hours) == "stale"


def test_asn_overnight_gap_is_not_stale() -> None:
    finished = datetime(2026, 10, 8, 22, 40, tzinfo=timezone.utc)
    success = _run(status="success", finished_at=finished)
    morning = datetime(2026, 10, 9, 8, 0, tzinfo=timezone.utc)
    after_one_slot = datetime(2026, 10, 9, 12, 40, tzinfo=timezone.utc)
    second_slot = datetime(2026, 10, 9, 17, 30, tzinfo=timezone.utc)
    assert classify_etl_health(success, _ASN, now=morning) == "ok"
    assert classify_etl_health(success, _ASN, now=after_one_slot) == "ok"
    assert classify_etl_health(success, _ASN, now=second_slot) == "stale"


def test_weekly_clients_stale_after_two_mondays() -> None:
    finished = datetime(2026, 10, 5, 3, 10, tzinfo=timezone.utc)
    success = _run(status="success", finished_at=finished)
    next_monday = datetime(2026, 10, 12, 3, 0, tzinfo=timezone.utc)
    monday_after = datetime(2026, 10, 19, 3, 0, tzinfo=timezone.utc)
    assert classify_etl_health(success, _CLIENTS, now=next_monday) == "ok"
    assert classify_etl_health(success, _CLIENTS, now=monday_after) == "stale"


def test_fresh_running_is_ok_and_stuck_running_is_stale() -> None:
    now = datetime(2026, 10, 8, 16, 20, tzinfo=timezone.utc)
    fresh = _run(status="running", finished_at=None, started_at=now)
    assert classify_etl_health(fresh, _ORDERS, now=now) == "ok"
    stuck = _run(
        status="running",
        finished_at=None,
        started_at=datetime(2026, 10, 6, 6, 0, tzinfo=timezone.utc),
    )
    assert classify_etl_health(stuck, _QBO, now=now) == "stale"


def test_serialize_etl_run_uses_utc_iso() -> None:
    result = serialize_etl_run(
        {
            "id": 9,
            "pipeline": "quickbooks_qbo",
            "started_at": datetime(2026, 10, 8, 6, 0, tzinfo=timezone.utc),
            "finished_at": datetime(2026, 10, 8, 6, 4, 5),
            "status": "success",
            "rows_upserted": None,
            "error_message": None,
            "triggered_by": "scheduler",
        }
    )
    assert result == {
        "status": "success",
        "startedAt": "2026-10-08T06:00:00+00:00",
        "finishedAt": "2026-10-08T06:04:05+00:00",
        "rowsUpserted": 0,
        "errorMessage": None,
        "triggeredBy": "scheduler",
        "id": 9,
        "pipeline": "quickbooks_qbo",
    }
    assert serialize_etl_run(None) is None


def test_etl_router_is_mounted_under_api_prefix() -> None:
    from api.app.main import app

    paths = app.openapi()["paths"]
    assert "/api/etl/status" in paths
    assert "/api/etl/runs" in paths
