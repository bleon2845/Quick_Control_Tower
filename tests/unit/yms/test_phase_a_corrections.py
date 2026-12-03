"""Correcciones de fase A: CREATE, revert real, UNSET, normalización, state_durations."""

from __future__ import annotations

from datetime import timedelta

import pytest

from qct.modules.yms.domain.appointment import (
    UNSET,
    Appointment,
    AppointmentReference,
    ReferenceType,
)
from qct.modules.yms.domain.errors import InvalidEmail, InvalidTransition, NothingToRevert
from qct.modules.yms.domain.history import ActorKind, can_revert, state_durations
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus, next_status
from tests.unit.yms.conftest_helpers import AT0, make_confirmed, make_request, make_slot


def test_constructors_register_create_and_next_status_rejects_create() -> None:
    _appt, created_req = make_request()
    assert created_req.action is AppointmentAction.CREATE
    assert created_req.from_status is None
    assert created_req.to_status is AppointmentStatus.REQUESTED

    _appt2, created_conf = make_confirmed()
    assert created_conf.action is AppointmentAction.CREATE
    assert created_conf.from_status is None
    assert created_conf.to_status is AppointmentStatus.CONFIRMED

    with pytest.raises(InvalidTransition):
        next_status(AppointmentStatus.REQUESTED, AppointmentAction.CREATE)


def test_revert_after_modify_goes_real_step() -> None:
    appt, created = make_request()
    appt, confirmed = appt.confirm(
        suggested_dock_id=1,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    appt, modified = appt.modify(
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        notes="edited",
    )
    changes = [created, confirmed, modified]
    assert can_revert(appt.status, changes) is True
    reverted, change = appt.revert(
        changes,
        reason_code="undo_confirm",
        comment=None,
        at=AT0 + timedelta(minutes=3),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.REQUESTED
    assert change.from_status is AppointmentStatus.CONFIRMED
    assert change.to_status is AppointmentStatus.REQUESTED


def test_revert_of_a_revert_raises() -> None:
    appt, created = make_request()
    appt, confirmed = appt.confirm(
        suggested_dock_id=1,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    changes = [created, confirmed]
    appt, reverted = appt.revert(
        changes,
        reason_code="undo",
        comment=None,
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    changes2 = [*changes, reverted]
    assert can_revert(appt.status, changes2) is False
    with pytest.raises(NothingToRevert):
        appt.revert(
            changes2,
            reason_code="again",
            comment=None,
            at=AT0 + timedelta(minutes=3),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_revert_on_fresh_create_nothing_to_revert() -> None:
    req, created_req = make_request()
    assert can_revert(req.status, [created_req]) is False
    with pytest.raises(NothingToRevert):
        req.revert(
            [created_req],
            reason_code="x",
            comment=None,
            at=AT0 + timedelta(minutes=1),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )

    conf, created_conf = make_confirmed()
    assert can_revert(conf.status, [created_conf]) is False
    with pytest.raises(NothingToRevert):
        conf.revert(
            [created_conf],
            reason_code="x",
            comment=None,
            at=AT0 + timedelta(minutes=1),
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )


def test_revert_after_reschedule_on_confirmed_goes_to_requested() -> None:
    """Reschedule no cuenta: el paso real a deshacer es confirm → requested."""
    appt, created = make_request(number="APT-26-00077")
    appt, confirmed = appt.confirm(
        suggested_dock_id=2,
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    appt, reshuffled, _sched = appt.reschedule(
        new_slot=make_slot(AT0 + timedelta(hours=3)),
        reason_code="delay",
        comment=None,
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    changes = [created, confirmed, reshuffled]
    assert can_revert(appt.status, changes) is True
    reverted, change = appt.revert(
        changes,
        reason_code="back",
        comment=None,
        at=AT0 + timedelta(minutes=3),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert reverted.status is AppointmentStatus.REQUESTED
    assert change.to_status is AppointmentStatus.REQUESTED


def test_state_durations_ignores_modify_and_reschedule() -> None:
    appt, created = make_confirmed()
    appt, modified = appt.modify(
        at=AT0 + timedelta(minutes=10),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        notes="n",
    )
    appt, rescheduled, _ = appt.reschedule(
        new_slot=make_slot(AT0 + timedelta(hours=2)),
        reason_code="move",
        comment=None,
        at=AT0 + timedelta(minutes=15),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    durations = state_durations(
        [created, modified, rescheduled],
        AT0 + timedelta(minutes=30),
    )
    assert len(durations) == 1
    assert durations[0].status is AppointmentStatus.CONFIRMED
    assert durations[0].minutes == 30
    assert durations[0].left_at is None


def test_state_durations_splits_on_revert() -> None:
    appt, created = make_request()
    appt, confirmed = appt.confirm(
        suggested_dock_id=1,
        at=AT0 + timedelta(minutes=5),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    appt, reverted = appt.revert(
        [created, confirmed],
        reason_code="undo",
        comment=None,
        at=AT0 + timedelta(minutes=20),
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    durations = state_durations(
        [created, confirmed, reverted],
        AT0 + timedelta(minutes=30),
    )
    assert [d.status for d in durations] == [
        AppointmentStatus.REQUESTED,
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.REQUESTED,
    ]
    assert durations[1].minutes == 15
    assert durations[2].minutes == 10


def test_modify_none_clears_fields_unset_keeps() -> None:
    appt, _ = make_confirmed()
    appt, _ = appt.modify(
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        plate="FL-ABC",
        notes="keep me",
    )
    kept, _ = appt.modify(
        at=AT0 + timedelta(minutes=2),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        carrier="only carrier",
    )
    assert kept.plate == "FL-ABC"
    assert kept.notes == "keep me"
    assert kept.carrier == "only carrier"

    cleared, _ = kept.modify(
        at=AT0 + timedelta(minutes=3),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        plate=None,
        notes=None,
    )
    assert cleared.plate is None
    assert cleared.notes is None
    assert cleared.carrier == "only carrier"
    assert UNSET is not None


def test_email_and_reference_normalization() -> None:
    appt, created = Appointment.request(
        number="APT-26-00088",
        site_id=1,
        client_id=1,
        slot=make_slot(),
        notify_emails=("Ops@Example.COM", "ops@example.com", "other@x.com"),
        references=(
            AppointmentReference(ReferenceType.ASN, "26000038"),
            AppointmentReference(ReferenceType.ASN, "26000038"),
            AppointmentReference(ReferenceType.ASN, "26000038"),
        ),
        at=AT0,
        actor_kind=ActorKind.USER,
        actor_ref="u",
    )
    assert appt.notify_emails == ("ops@example.com", "other@x.com")
    assert len(appt.references) == 1
    assert created.action is AppointmentAction.CREATE

    with pytest.raises(InvalidEmail):
        Appointment.request(
            number="APT-26-00089",
            site_id=1,
            client_id=1,
            slot=make_slot(),
            notify_emails=("bad-email",),
            at=AT0,
            actor_kind=ActorKind.USER,
            actor_ref="u",
        )

    appt2, _ = make_confirmed(number="APT-26-00090")
    appt2, _ = appt2.modify(
        at=AT0 + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="u",
        notify_emails=("A@X.com", "a@x.com"),
        references=(
            AppointmentReference(ReferenceType.ASN, "Asn-1"),
            AppointmentReference(ReferenceType.ASN, "asn-1"),
        ),
    )
    assert appt2.notify_emails == ("a@x.com",)
    assert len(appt2.references) == 1
