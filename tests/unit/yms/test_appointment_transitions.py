"""Flujo feliz, motivos, outbound, versión y línea de tiempo."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from qct.modules.yms.domain.appointment import (
    LATE_TOLERANCE_MINUTES,
    Appointment,
    AppointmentReference,
    ReferenceType,
)
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection
from qct.modules.yms.domain.errors import (
    DirectionNotEnabled,
    DockNotAvailable,
    InvalidTimeline,
    InvalidTransition,
    ReasonRequired,
)
from qct.modules.yms.domain.history import ActorKind
from qct.modules.yms.domain.status import AppointmentStatus
from tests.unit.yms.conftest_helpers import AT0, make_confirmed, make_dock, make_request, make_slot


def test_happy_path_request_to_completed() -> None:
    appt, _ = make_request()
    appt, _ = appt.confirm(
        suggested_dock_id=1,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u1",
    )
    assert appt.status is AppointmentStatus.CONFIRMED
    assert appt.version == 2
    appt, change = appt.check_in(
        at=AT0 + timedelta(minutes=5),
        actor_kind=ActorKind.USER,
        actor_ref="u1",
    )
    assert appt.status is AppointmentStatus.ARRIVED
    assert change.to_status is AppointmentStatus.ARRIVED
    dock = make_dock()
    appt, _ = appt.dock_in(
        dock=dock,
        at=AT0 + timedelta(minutes=10),
        actor_kind=ActorKind.USER,
        actor_ref="u1",
    )
    assert appt.dock_id == 1
    appt, _ = appt.complete(
        at=AT0 + timedelta(minutes=70),
        actor_kind=ActorKind.USER,
        actor_ref="u1",
    )
    assert appt.status is AppointmentStatus.COMPLETED
    assert appt.operation_minutes(now=AT0 + timedelta(minutes=70)) == 60


def test_reject_cancel_require_reason() -> None:
    appt, _ = make_request()
    with pytest.raises(ReasonRequired):
        appt.reject(reason_code="", comment=None, at=AT0 + timedelta(minutes=1), actor_kind=ActorKind.USER, actor_ref="u")
    appt, _ = make_confirmed()
    with pytest.raises(ReasonRequired):
        appt.cancel(reason_code="  ", comment=None, at=AT0 + timedelta(minutes=1), actor_kind=ActorKind.USER, actor_ref="u")


def test_outbound_not_enabled() -> None:
    with pytest.raises(DirectionNotEnabled):
        Appointment.request(
            number="APT-26-00009",
            site_id=1,
            client_id=1,
            slot=make_slot(),
            references=(AppointmentReference(ReferenceType.ASN, "26000038"),),
            direction=Direction.OUTBOUND,
            suggested_dock_id=1,
            at=AT0,
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_late_arrival_tolerance_edge() -> None:
    appt, _ = make_confirmed(slot=make_slot(AT0))
    on_time = AT0 + timedelta(minutes=LATE_TOLERANCE_MINUTES)
    appt_ok, _ = appt.check_in(at=on_time, actor_kind=ActorKind.USER, actor_ref="u")
    assert appt_ok.arrived_late is False

    appt2, _ = make_confirmed(number="APT-26-00011", slot=make_slot(AT0))
    late = AT0 + timedelta(minutes=LATE_TOLERANCE_MINUTES + 1)
    appt_late, _ = appt2.check_in(at=late, actor_kind=ActorKind.USER, actor_ref="u")
    assert appt_late.arrived_late is True


def test_dock_in_rejects_incompatible_dock() -> None:
    appt, _ = make_confirmed()
    appt, _ = appt.check_in(at=AT0 + timedelta(minutes=1), actor_kind=ActorKind.USER, actor_ref="u")
    bad = Dock(
        id=9,
        site_id=1,
        code="D-09",
        name="Out only",
        direction=DockDirection.OUTBOUND,
        is_active=True,
    )
    with pytest.raises(DockNotAvailable):
        appt.dock_in(dock=bad, at=AT0 + timedelta(minutes=2), actor_kind=ActorKind.USER, actor_ref="u")


def test_non_monotonic_timeline() -> None:
    appt, _ = make_confirmed()
    appt, _ = appt.check_in(at=AT0 + timedelta(minutes=10), actor_kind=ActorKind.USER, actor_ref="u")
    with pytest.raises(InvalidTimeline):
        appt.dock_in(
            dock=make_dock(),
            at=AT0 + timedelta(minutes=5),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_version_increments() -> None:
    appt, _ = make_request()
    assert appt.version == 1
    appt, _ = appt.confirm(
        suggested_dock_id=1,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert appt.version == 2


def test_invalid_transition_from_arrived() -> None:
    appt, _ = make_confirmed()
    appt, _ = appt.check_in(at=AT0 + timedelta(minutes=1), actor_kind=ActorKind.USER, actor_ref="u")
    with pytest.raises(InvalidTransition):
        appt.complete(at=AT0 + timedelta(minutes=2), actor_kind=ActorKind.USER, actor_ref="u")


def test_mark_no_show_before_tolerance() -> None:
    appt, _ = make_confirmed(slot=make_slot(AT0))
    with pytest.raises(InvalidTransition):
        appt.mark_no_show(
            reason_code="no_show",
            comment=None,
            at=AT0 + timedelta(minutes=10),
            actor_kind=ActorKind.USER,
            actor_ref="u",
            no_show_after_minutes=30,
        )
