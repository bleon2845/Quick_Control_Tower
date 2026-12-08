"""Revert, reschedule y state_durations."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from qct.modules.yms.domain.errors import InvalidSlot, NothingToRevert, ReasonRequired
from qct.modules.yms.domain.history import ActorKind, StatusChange, can_revert, state_durations
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from tests.unit.yms.conftest_helpers import AT0, make_confirmed, make_dock, make_request, make_slot


def _confirm_and_arrive():
    appt, created = make_confirmed()
    appt, check = appt.check_in(
        at=AT0 + timedelta(minutes=5),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    return appt, [created, check], check


def test_revert_arrived_to_confirmed_clears_arrival() -> None:
    appt, changes, _last = _confirm_and_arrive()
    assert appt.arrived_at is not None
    reverted, change = appt.revert(
        changes,
        reason_code="ops_error",
        comment="undo check-in",
        at=AT0 + timedelta(minutes=6),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.CONFIRMED
    assert reverted.arrived_at is None
    assert reverted.arrived_late is False
    assert reverted.captured_plate is None
    assert change.is_revert is True
    assert change.action is AppointmentAction.REVERT


def test_revert_at_dock_clears_dock() -> None:
    appt, changes, _ = _confirm_and_arrive()
    appt, docked = appt.dock_in(
        dock=make_dock(),
        at=AT0 + timedelta(minutes=8),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    changes = [*changes, docked]
    reverted, _ = appt.revert(
        changes,
        reason_code="wrong_dock",
        comment=None,
        at=AT0 + timedelta(minutes=9),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.ARRIVED
    assert reverted.dock_id is None
    assert reverted.docked_at is None


def test_revert_completed_to_at_dock() -> None:
    appt, changes, _ = _confirm_and_arrive()
    appt, docked = appt.dock_in(
        dock=make_dock(),
        at=AT0 + timedelta(minutes=8),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    appt, completed = appt.complete(
        at=AT0 + timedelta(minutes=40),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    changes = [*changes, docked, completed]
    reverted, _ = appt.revert(
        changes,
        reason_code="reopen",
        comment=None,
        at=AT0 + timedelta(minutes=41),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.AT_DOCK
    assert reverted.completed_at is None


def test_revert_confirmed_to_requested_keeps_suggested_dock() -> None:
    appt, created = make_request(suggested_dock_id=3)
    appt, confirmed = appt.confirm(
        suggested_dock_id=3,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    reverted, _ = appt.revert(
        [created, confirmed],
        reason_code="need_review",
        comment=None,
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.REQUESTED
    assert reverted.suggested_dock_id == 3


def test_revert_terminal_returns_previous() -> None:
    appt, created = make_request()
    appt, rejected = appt.reject(
        reason_code="bad_data",
        comment=None,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    reverted, _ = appt.revert(
        [created, rejected],
        reason_code="undo",
        comment=None,
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.REQUESTED


def test_revert_requires_reason_and_nothing_to_revert_on_create() -> None:
    appt, created = make_request()
    with pytest.raises(ReasonRequired):
        appt.revert(
            [created],
            reason_code="",
            comment=None,
            at=AT0 + timedelta(minutes=1),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )
    with pytest.raises(NothingToRevert):
        appt.revert(
            [created],
            reason_code="x",
            comment=None,
            at=AT0 + timedelta(minutes=1),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_revert_never_skips_more_than_one_step() -> None:
    appt, changes, check = _confirm_and_arrive()
    appt, docked = appt.dock_in(
        dock=make_dock(),
        at=AT0 + timedelta(minutes=8),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    changes = [*changes, docked]
    reverted, _ = appt.revert(
        changes,
        reason_code="one_step",
        comment=None,
        at=AT0 + timedelta(minutes=9),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.ARRIVED
    assert check.to_status is AppointmentStatus.ARRIVED


def test_reschedule_creates_schedule_change_and_keeps_number() -> None:
    appt, _ = make_confirmed(number="APT-26-00437")
    new_slot = make_slot(AT0 + timedelta(days=1), minutes=60)
    updated, change, schedule = appt.reschedule(
        new_slot=new_slot,
        reason_code="carrier_delay",
        comment="vessel moved",
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        suggested_dock_id=2,
    )
    assert updated.number == "APT-26-00437"
    assert updated.reschedule_count == 1
    assert updated.slot == new_slot
    assert change.action is AppointmentAction.RESCHEDULE
    assert schedule.previous_start == AT0
    assert schedule.new_start == new_slot.start_utc
    with pytest.raises(InvalidSlot):
        updated.reschedule(
            new_slot=new_slot,
            reason_code="same",
            comment=None,
            at=AT0 + timedelta(minutes=3),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_state_durations_open_current_and_with_revert() -> None:
    t0 = AT0
    changes = [
        StatusChange(
            from_status=None,
            to_status=AppointmentStatus.CONFIRMED,
            action=AppointmentAction.CREATE,
            reason_code=None,
            comment=None,
            occurred_at=t0,
            actor_kind=ActorKind.USER,
            actor_ref="u",
        ),
        StatusChange(
            from_status=AppointmentStatus.CONFIRMED,
            to_status=AppointmentStatus.ARRIVED,
            action=AppointmentAction.CHECK_IN,
            reason_code=None,
            comment=None,
            occurred_at=t0 + timedelta(minutes=10),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        ),
        StatusChange(
            from_status=AppointmentStatus.ARRIVED,
            to_status=AppointmentStatus.CONFIRMED,
            action=AppointmentAction.REVERT,
            reason_code="undo",
            comment=None,
            occurred_at=t0 + timedelta(minutes=20),
            actor_kind=ActorKind.USER,
            actor_ref="u",
            is_revert=True,
        ),
    ]
    now = t0 + timedelta(minutes=50)
    durations = state_durations(changes, now)
    assert len(durations) == 3
    assert durations[0].minutes == 10
    assert durations[1].minutes == 10
    assert durations[1].left_at is not None
    assert durations[2].status is AppointmentStatus.CONFIRMED
    assert durations[2].left_at is None
    assert durations[2].minutes == 30


def test_state_durations_across_dst_spring_day() -> None:
    start = datetime(2027, 3, 14, 6, 0, tzinfo=timezone.utc)
    changes = [
        StatusChange(
            from_status=None,
            to_status=AppointmentStatus.CONFIRMED,
            action=AppointmentAction.CREATE,
            reason_code=None,
            comment=None,
            occurred_at=start,
            actor_kind=ActorKind.SYSTEM,
            actor_ref=None,
        )
    ]
    end = start + timedelta(hours=5)
    durations = state_durations(changes, end)
    assert durations[0].minutes == 5 * 60


def test_can_revert_after_check_in() -> None:
    appt, changes, _ = _confirm_and_arrive()
    assert can_revert(appt.status, changes) is True
