"""Unit tests for Commercial Activity KPIs (no DB)."""

from __future__ import annotations

import pandas as pd

from api.app.services.commercial.activity_service import (
    _classify_outreach,
    _is_open_followup,
    _build_owner_rows,
)


def test_classify_outreach_email_call_event():
    assert _classify_outreach(pd.Series({"activity_module": "Tasks", "subject": "EMAIL"})) == "email"
    assert _classify_outreach(pd.Series({"activity_module": "Tasks", "subject": "LLAMADA"})) == "call"
    assert _classify_outreach(pd.Series({"activity_module": "Calls", "subject": "x"})) == "call"
    assert _classify_outreach(pd.Series({"activity_module": "Events", "subject": "Meet"})) == "event"
    assert _classify_outreach(pd.Series({"activity_module": "Tasks", "subject": "PROJECT"})) == "other"


def test_open_followup_statuses():
    assert _is_open_followup(pd.Series({"activity_module": "Tasks", "status": "En curso"}))
    assert _is_open_followup(pd.Series({"activity_module": "Tasks", "status": "Not Started"}))
    assert not _is_open_followup(pd.Series({"activity_module": "Tasks", "status": "Completado"}))
    assert not _is_open_followup(pd.Series({"activity_module": "Calls", "status": "En curso"}))


def test_build_owner_rows_ranks_by_volume():
    period = pd.DataFrame(
        [
            {
                "owner_name": "B",
                "related_module": "Accounts",
                "related_to": "Acme",
                "_outreach": "email",
                "_open_fu": False,
            },
            {
                "owner_name": "A",
                "related_module": "Accounts",
                "related_to": "Beta",
                "_outreach": "call",
                "_open_fu": True,
            },
            {
                "owner_name": "A",
                "related_module": "Accounts",
                "related_to": "Gamma",
                "_outreach": "email",
                "_open_fu": False,
            },
        ]
    )
    rows = _build_owner_rows(period)
    assert rows[0]["ownerName"] == "A"
    assert rows[0]["rank"] == 1
    assert rows[0]["activityCount"] == 2
    assert rows[0]["accountsTouched"] == 2
    assert rows[0]["emailCount"] == 1
    assert rows[0]["callCount"] == 1
    assert rows[0]["openFollowUps"] == 1
    assert rows[1]["ownerName"] == "B"
    assert rows[1]["rank"] == 2
