"""Conflictos de muelle y correos."""

from __future__ import annotations

from datetime import timedelta

import pytest

from qct.modules.yms.domain.conflicts import BookedSlot, ensure_dock_free, find_conflicts
from qct.modules.yms.domain.contact import EmailAddress, merge_recipients
from qct.modules.yms.domain.errors import DockNotAvailable, InvalidEmail
from qct.modules.yms.domain.status import AppointmentStatus
from tests.unit.yms.conftest_helpers import AT0, make_slot


def test_find_conflicts_only_active_same_dock() -> None:
    slot = make_slot(AT0, minutes=60)
    booked = (
        BookedSlot(1, slot, AppointmentStatus.CONFIRMED, "APT-1"),
        BookedSlot(1, make_slot(AT0 + timedelta(hours=2)), AppointmentStatus.COMPLETED, "APT-2"),
        BookedSlot(2, slot, AppointmentStatus.ARRIVED, "APT-3"),
    )
    hits = find_conflicts(1, make_slot(AT0 + timedelta(minutes=30), minutes=60), booked)
    assert len(hits) == 1
    assert hits[0].appointment_number == "APT-1"
    ensure_dock_free(1, make_slot(AT0 + timedelta(hours=3)), booked)
    with pytest.raises(DockNotAvailable):
        ensure_dock_free(1, make_slot(AT0 + timedelta(minutes=15)), booked)
    ensure_dock_free(
        1,
        make_slot(AT0 + timedelta(minutes=15)),
        booked,
        ignore_number="APT-1",
    )


def test_email_normalize_and_merge() -> None:
    assert EmailAddress("  Ops@Example.COM ").value == "ops@example.com"
    with pytest.raises(InvalidEmail):
        EmailAddress("not-an-email")
    merged = merge_recipients(
        ("a@x.com", "b@x.com"),
        ("B@x.com", "c@x.com"),
    )
    assert merged == ("a@x.com", "b@x.com", "c@x.com")
