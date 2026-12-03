"""Transiciones válidas e inválidas."""

from __future__ import annotations

import pytest

from qct.modules.yms.domain.errors import InvalidTransition
from qct.modules.yms.domain.status import (
    ACTIVE_STATUSES,
    REASON_REQUIRED_ACTIONS,
    TERMINAL_STATUSES,
    AppointmentAction,
    AppointmentStatus,
    allowed_actions,
    next_status,
)

_VALID = [
    (AppointmentStatus.REQUESTED, AppointmentAction.CONFIRM, AppointmentStatus.CONFIRMED),
    (AppointmentStatus.REQUESTED, AppointmentAction.REJECT, AppointmentStatus.REJECTED),
    (AppointmentStatus.REQUESTED, AppointmentAction.MODIFY, AppointmentStatus.REQUESTED),
    (AppointmentStatus.REQUESTED, AppointmentAction.RESCHEDULE, AppointmentStatus.REQUESTED),
    (AppointmentStatus.REQUESTED, AppointmentAction.CANCEL, AppointmentStatus.CANCELLED),
    (AppointmentStatus.CONFIRMED, AppointmentAction.MODIFY, AppointmentStatus.CONFIRMED),
    (AppointmentStatus.CONFIRMED, AppointmentAction.RESCHEDULE, AppointmentStatus.CONFIRMED),
    (AppointmentStatus.CONFIRMED, AppointmentAction.CANCEL, AppointmentStatus.CANCELLED),
    (AppointmentStatus.CONFIRMED, AppointmentAction.MARK_NO_SHOW, AppointmentStatus.NO_SHOW),
    (AppointmentStatus.CONFIRMED, AppointmentAction.CHECK_IN, AppointmentStatus.ARRIVED),
    (AppointmentStatus.ARRIVED, AppointmentAction.DOCK_IN, AppointmentStatus.AT_DOCK),
    (AppointmentStatus.AT_DOCK, AppointmentAction.COMPLETE, AppointmentStatus.COMPLETED),
]


@pytest.mark.parametrize(("current", "action", "expected"), _VALID)
def test_valid_transitions(
    current: AppointmentStatus,
    action: AppointmentAction,
    expected: AppointmentStatus,
) -> None:
    assert next_status(current, action) is expected


def test_all_invalid_forward_pairs() -> None:
    valid = {(current, action) for current, action, _expected in _VALID}
    for status in AppointmentStatus:
        for action in AppointmentAction:
            if action in (AppointmentAction.REVERT, AppointmentAction.CREATE):
                with pytest.raises(InvalidTransition):
                    next_status(status, action)
                continue
            if (status, action) in valid:
                continue
            with pytest.raises(InvalidTransition):
                next_status(status, action)


def test_active_and_terminal_partition() -> None:
    assert ACTIVE_STATUSES.isdisjoint(TERMINAL_STATUSES)
    assert ACTIVE_STATUSES | TERMINAL_STATUSES == frozenset(AppointmentStatus)


def test_reason_required_actions() -> None:
    assert AppointmentAction.REJECT in REASON_REQUIRED_ACTIONS
    assert AppointmentAction.REVERT in REASON_REQUIRED_ACTIONS
    assert AppointmentAction.CHECK_IN not in REASON_REQUIRED_ACTIONS


def test_allowed_actions_exclude_create_and_revert() -> None:
    assert AppointmentAction.REVERT not in allowed_actions(AppointmentStatus.CONFIRMED)
    assert AppointmentAction.CREATE not in allowed_actions(AppointmentStatus.REQUESTED)
    assert AppointmentAction.CHECK_IN in allowed_actions(AppointmentStatus.CONFIRMED)
    assert allowed_actions(AppointmentStatus.COMPLETED) == frozenset()
