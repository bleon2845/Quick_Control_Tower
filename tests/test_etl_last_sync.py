"""Serialization of etl_sync_run rows for dashboard lastSync."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch

from api.app.services.kpi.common import with_kpi_last_sync
from services.etl.sync_run_log import serialize_etl_last_sync


def test_serialize_last_sync_naive_datetime_assumes_utc() -> None:
    stamp = datetime(2026, 9, 21, 16, 30, 5)
    result = serialize_etl_last_sync(
        {"finished_at": stamp, "rows_upserted": 12, "status": "success"}
    )
    assert result == {
        "finishedAt": "2026-09-21T16:30:05+00:00",
        "rowsUpserted": 12,
        "status": "success",
    }


def test_serialize_last_sync_aware_datetime() -> None:
    stamp = datetime(2026, 9, 21, 16, 30, 5, tzinfo=timezone.utc)
    result = serialize_etl_last_sync(
        {"finished_at": stamp, "rows_upserted": None, "status": "success"}
    )
    assert result is not None
    assert result["finishedAt"] == "2026-09-21T16:30:05+00:00"
    assert result["rowsUpserted"] == 0


def test_serialize_last_sync_none_row() -> None:
    assert serialize_etl_last_sync(None) is None


def test_with_kpi_last_sync_nests_under_meta() -> None:
    last_sync = {"finishedAt": "2026-09-21T16:30:05+00:00", "rowsUpserted": 3, "status": "success"}
    with patch("api.app.services.kpi.common.get_pipeline_last_sync", return_value=last_sync):
        payload = with_kpi_last_sync(
            {"empty": False, "meta": {"clients": ["All"]}},
            "mintsoft_asn",
        )
    assert payload["meta"]["clients"] == ["All"]
    assert payload["meta"]["lastSync"] == last_sync
    assert payload["empty"] is False
