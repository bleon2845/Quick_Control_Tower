"""Casos de uso de patio: check-in, dock-in, complete, no-show, revert."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from qct.modules.yms.application.commands.check_in_appointment import (
    CheckInAppointment,
    CheckInAppointmentHandler,
)
from qct.modules.yms.application.commands.complete_appointment import (
    CompleteAppointment,
    CompleteAppointmentHandler,
)
from qct.modules.yms.application.commands.dock_in_appointment import (
    DockInAppointment,
    DockInAppointmentHandler,
)
from qct.modules.yms.application.commands.mark_no_show_appointment import (
    MarkNoShowAppointment,
    MarkNoShowAppointmentHandler,
)
from qct.modules.yms.application.commands.revert_appointment import (
    RevertAppointment,
    RevertAppointmentHandler,
)
from qct.modules.yms.application.dto import AppointmentDetailRow, ReasonCodeRow
from qct.modules.yms.application.queries.get_appointment import (
    GetAppointment,
    GetAppointmentHandler,
)
from qct.modules.yms.application.queries.get_dock_options import (
    GetDockOptions,
    GetDockOptionsHandler,
)
from qct.modules.yms.application.scope import ClientScope, YmsForbidden
from qct.modules.yms.domain.appointment import AppointmentSource
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Direction, DockDirection, DockKind
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    DockNotAvailable,
    DockNotFound,
    InvalidTransition,
    NothingToRevert,
    ReasonRequired,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.history import ActorKind, StatusChange
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from tests.unit.yms.conftest_helpers import (
    AT0,
    make_confirmed,
    make_dock,
    make_request,
    make_slot,
)
from tests.unit.yms.fakes import (
    FakeAppointmentRepo,
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)

NOW = AT0 + timedelta(minutes=15)
STAFF = ClientScope(False, None, None)
CLIENT = ClientScope(True, 10, sample_client(client_id=10))


def _features(*keys: str) -> dict:
    return {
        "full_access": False,
        "items": [
            {
                "page_key": "yms",
                "feature_key": key,
                "can_read": True,
                "can_write": True,
            }
            for key in keys
        ],
    }


def _reason(action: str, code: str = "capacity") -> ReasonCodeRow:
    return ReasonCodeRow(
        action=action,
        code=code,
        label_en=code,
        label_es=code,
        sort_order=1,
        is_active=True,
    )


def _catalog(**overrides: object) -> FakeCatalog:
    site = sample_site()
    values: dict[str, object] = dict(
        sites_rows=[
            replace(
                site,
                late_tolerance_minutes=10,
                no_show_after_minutes=20,
            )
        ],
        docks_rows=[
            sample_dock(),
            sample_dock(dock_id=2),
            sample_dock(dock_id=9, kind=DockKind.RAMP),
        ],
        windows=[weekday_window(1, 3)],
        clients_rows=[sample_client()],
        reasons=[
            _reason("mark_no_show"),
            _reason("mark_no_show", "other"),
            _reason("revert"),
            _reason("revert", "other"),
        ],
    )
    values.update(overrides)
    return FakeCatalog(**values)  # type: ignore[arg-type]


def _repo_with(*items: tuple) -> FakeAppointmentRepo:
    repo = FakeAppointmentRepo()
    for appointment, change in items:
        repo.add(appointment, change)
    repo.docks[1] = make_dock(dock_id=1)
    repo.docks[2] = make_dock(dock_id=2)
    repo.docks[9] = make_dock(dock_id=9, kind=DockKind.RAMP)
    return repo


def _advance_to_arrived(number: str = "APT-26-10001"):
    confirmed, change = make_confirmed(number=number, suggested_dock_id=1)
    repo = _repo_with((confirmed, change))
    CheckInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())(
        CheckInAppointment(
            number=number,
            observed_plate=None,
            comment=None,
            expected_version=confirmed.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("check_in"),
            now=NOW,
        )
    )
    return repo, repo.by_number[number]


# --- check-in ---


def test_check_in_happy_on_time_and_late() -> None:
    confirmed, change = make_confirmed(number="APT-26-10010")
    repo = _repo_with((confirmed, change))
    handler = CheckInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    # NOW = start+15, tolerancia sitio = 10 → tarde
    handler(
        CheckInAppointment(
            number="APT-26-10010",
            observed_plate=" ABC123 ",
            comment="gate",
            expected_version=confirmed.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("check_in"),
            now=NOW,
        )
    )
    late = repo.by_number["APT-26-10010"]
    assert late.status is AppointmentStatus.ARRIVED
    assert late.arrived_late is True
    assert late.captured_plate == "ABC123"

    early, c2 = make_confirmed(number="APT-26-10011")
    repo2 = _repo_with((early, c2))
    CheckInAppointmentHandler(FakeUnitOfWork(), repo2, _catalog())(
        CheckInAppointment(
            number="APT-26-10011",
            observed_plate=None,
            comment=None,
            expected_version=early.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("check_in"),
            now=AT0 + timedelta(minutes=5),
        )
    )
    assert repo2.by_number["APT-26-10011"].arrived_late is False


def test_check_in_guards() -> None:
    confirmed, change = make_confirmed(number="APT-26-10012")
    other, c2 = make_confirmed(number="APT-26-10013", suggested_dock_id=1)
    other = replace(other, client_id=99)
    requested, cr = make_request(number="APT-26-10014")
    repo = _repo_with((confirmed, change), (other, c2), (requested, cr))
    handler = CheckInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    cmd = dict(
        observed_plate=None,
        comment=None,
        actor_user_id=7,
        features=_features("check_in"),
        now=NOW,
    )
    with pytest.raises(InvalidTransition):
        handler(
            CheckInAppointment(
                number="APT-26-10014",
                expected_version=requested.version,
                scope=STAFF,
                **cmd,
            )
        )
    with pytest.raises(YmsForbidden):
        handler(
            CheckInAppointment(
                number="APT-26-10012",
                expected_version=confirmed.version,
                scope=STAFF,
                features=_features(),
                observed_plate=None,
                comment=None,
                actor_user_id=7,
                now=NOW,
            )
        )
    with pytest.raises(AppointmentNotFound):
        handler(
            CheckInAppointment(
                number="APT-26-10013",
                expected_version=other.version,
                scope=CLIENT,
                **cmd,
            )
        )
    with pytest.raises(YmsForbidden):
        handler(
            CheckInAppointment(
                number="APT-26-10012",
                expected_version=confirmed.version,
                scope=CLIENT,
                **cmd,
            )
        )
    with pytest.raises(VersionConflict):
        handler(
            CheckInAppointment(
                number="APT-26-10012",
                expected_version=9,
                scope=STAFF,
                **cmd,
            )
        )


# --- dock-in ---


def test_dock_in_happy_and_ramp() -> None:
    repo, arrived = _advance_to_arrived("APT-26-10101")
    handler = DockInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    handler(
        DockInAppointment(
            number="APT-26-10101",
            dock_id=9,
            comment=None,
            expected_version=arrived.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("dock_in"),
            now=NOW + timedelta(minutes=5),
        )
    )
    updated = repo.by_number["APT-26-10101"]
    assert updated.status is AppointmentStatus.AT_DOCK
    assert updated.dock_id == 9


def test_dock_in_busy_physical_and_future_ok() -> None:
    repo, arrived = _advance_to_arrived("APT-26-10102")
    other, _ = make_confirmed(number="APT-26-10103", suggested_dock_id=1)
    other_at, _ = other.check_in(
        at=NOW,
        actor_kind=ActorKind.USER,
        actor_ref="1",
        late_tolerance_minutes=60,
    )
    other_docked, change = other_at.dock_in(
        dock=make_dock(dock_id=1),
        at=NOW + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="1",
    )
    repo.add(other_docked, change)
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=other_docked.slot,
            status=AppointmentStatus.AT_DOCK,
            appointment_number="APT-26-10103",
        )
    )
    handler = DockInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(DockNotAvailable) as exc:
        handler(
            DockInAppointment(
                number="APT-26-10102",
                dock_id=1,
                comment=None,
                expected_version=arrived.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("dock_in"),
                now=NOW + timedelta(minutes=5),
            )
        )
    assert exc.value.busy_with == "APT-26-10103"

    # Reserva futura en D-02: no bloquea dock_in.
    future = make_slot(AT0 + timedelta(hours=3))
    repo.booked.append(
        BookedSlot(
            dock_id=2,
            slot=future,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-10999",
        )
    )
    handler(
        DockInAppointment(
            number="APT-26-10102",
            dock_id=2,
            comment=None,
            expected_version=arrived.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("dock_in"),
            now=NOW + timedelta(minutes=5),
        )
    )
    assert repo.by_number["APT-26-10102"].dock_id == 2


def test_dock_in_wrong_site_and_direction() -> None:
    repo, arrived = _advance_to_arrived("APT-26-10104")
    repo.docks[8] = replace(make_dock(dock_id=8), site_id=99)
    handler = DockInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(DockNotFound):
        handler(
            DockInAppointment(
                number="APT-26-10104",
                dock_id=8,
                comment=None,
                expected_version=arrived.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("dock_in"),
                now=NOW,
            )
        )
    repo.docks[2] = make_dock(dock_id=2, direction=DockDirection.OUTBOUND)
    with pytest.raises(DockNotAvailable):
        handler(
            DockInAppointment(
                number="APT-26-10104",
                dock_id=2,
                comment=None,
                expected_version=arrived.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("dock_in"),
                now=NOW,
            )
        )


# --- complete / no-show ---


def test_complete_happy() -> None:
    repo, arrived = _advance_to_arrived("APT-26-10201")
    DockInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())(
        DockInAppointment(
            number="APT-26-10201",
            dock_id=1,
            comment=None,
            expected_version=arrived.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("dock_in"),
            now=NOW,
        )
    )
    at_dock = repo.by_number["APT-26-10201"]
    CompleteAppointmentHandler(FakeUnitOfWork(), repo, _catalog())(
        CompleteAppointment(
            number="APT-26-10201",
            comment="done",
            expected_version=at_dock.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("complete"),
            now=NOW + timedelta(hours=1),
        )
    )
    assert repo.by_number["APT-26-10201"].status is AppointmentStatus.COMPLETED


def test_mark_no_show_timing_and_reason() -> None:
    confirmed, change = make_confirmed(number="APT-26-10210")
    repo = _repo_with((confirmed, change))
    handler = MarkNoShowAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(InvalidTransition):
        handler(
            MarkNoShowAppointment(
                number="APT-26-10210",
                reason_code="capacity",
                comment=None,
                expected_version=confirmed.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("mark_no_show"),
                now=AT0 + timedelta(minutes=10),
            )
        )
    with pytest.raises(ReasonRequired):
        handler(
            MarkNoShowAppointment(
                number="APT-26-10210",
                reason_code="",
                comment=None,
                expected_version=confirmed.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("mark_no_show"),
                now=AT0 + timedelta(minutes=25),
            )
        )
    handler(
        MarkNoShowAppointment(
            number="APT-26-10210",
            reason_code="capacity",
            comment=None,
            expected_version=confirmed.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("mark_no_show"),
            now=AT0 + timedelta(minutes=25),
        )
    )
    assert repo.by_number["APT-26-10210"].status is AppointmentStatus.NO_SHOW


# --- revert ---


def test_revert_keeps_suggested_and_clears_dock() -> None:
    confirmed, change = make_confirmed(number="APT-26-10301", suggested_dock_id=1)
    repo = _repo_with((confirmed, change))
    handler = RevertAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    handler(
        RevertAppointment(
            number="APT-26-10301",
            reason_code="capacity",
            comment=None,
            expected_version=confirmed.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("revert_status"),
            now=NOW,
        )
    )
    requested = repo.by_number["APT-26-10301"]
    assert requested.status is AppointmentStatus.REQUESTED
    assert requested.suggested_dock_id == 1

    repo2, arrived = _advance_to_arrived("APT-26-10302")
    DockInAppointmentHandler(FakeUnitOfWork(), repo2, _catalog())(
        DockInAppointment(
            number="APT-26-10302",
            dock_id=1,
            comment=None,
            expected_version=arrived.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("dock_in"),
            now=NOW,
        )
    )
    at_dock = repo2.by_number["APT-26-10302"]
    RevertAppointmentHandler(FakeUnitOfWork(), repo2, _catalog())(
        RevertAppointment(
            number="APT-26-10302",
            reason_code="capacity",
            comment=None,
            expected_version=at_dock.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("revert_status"),
            now=NOW + timedelta(minutes=5),
        )
    )
    back = repo2.by_number["APT-26-10302"]
    assert back.status is AppointmentStatus.ARRIVED
    assert back.dock_id is None


def test_revert_busy_dock_and_nothing() -> None:
    confirmed, change = make_confirmed(number="APT-26-10310")
    cancelled, cancel_change = confirmed.cancel(
        reason_code="capacity",
        comment=None,
        at=NOW,
        actor_kind=ActorKind.USER,
        actor_ref="1",
    )
    repo = FakeAppointmentRepo()
    repo.docks[1] = make_dock(dock_id=1)
    repo.by_number["APT-26-10310"] = cancelled
    repo.history["APT-26-10310"] = [change, cancel_change]
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=cancelled.slot,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-18888",
        )
    )
    handler = RevertAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(DockNotAvailable) as exc:
        handler(
            RevertAppointment(
                number="APT-26-10310",
                reason_code="capacity",
                comment=None,
                expected_version=cancelled.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("revert_status"),
                now=NOW + timedelta(minutes=1),
            )
        )
    assert exc.value.busy_with == "APT-26-18888"

    fresh, created = make_request(number="APT-26-10311")
    repo2 = _repo_with((fresh, created))
    with pytest.raises(NothingToRevert):
        RevertAppointmentHandler(FakeUnitOfWork(), repo2, _catalog())(
            RevertAppointment(
                number="APT-26-10311",
                reason_code="capacity",
                comment=None,
                expected_version=fresh.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("revert_status"),
                now=NOW,
            )
        )


# --- get appointment / dock options ---


class _DetailReads:
    def __init__(self, row: AppointmentDetailRow) -> None:
        self.row = row

    def detail(self, number: str, client_id: int | None = None) -> AppointmentDetailRow | None:
        if number != self.row.number:
            return None
        if client_id is not None and client_id != self.row.client_id:
            return None
        return self.row


def _detail_row(**overrides: object) -> AppointmentDetailRow:
    values: dict[str, object] = dict(
        number="APT-26-10401",
        status=AppointmentStatus.CONFIRMED,
        site_id=1,
        client_id=10,
        client_shortname="LANDERS",
        client_name="Landers",
        direction=Direction.INBOUND,
        start_at=AT0,
        end_at=AT0 + timedelta(hours=1),
        suggested_dock_id=1,
        dock_id=None,
        references=(),
        notify_emails=(),
        notes=None,
        carrier=None,
        vehicle_type=None,
        container_or_trailer=None,
        plate=None,
        driver_name=None,
        driver_phone=None,
        expected_pallets=None,
        expected_cartons=None,
        source=AppointmentSource.MANUAL,
        source_ref=None,
        arrived_late=False,
        arrived_at=None,
        docked_at=None,
        completed_at=None,
        captured_plate=None,
        plate_confidence=None,
        reschedule_count=0,
        version=2,
        status_history=(
            StatusChange(
                from_status=None,
                to_status=AppointmentStatus.REQUESTED,
                action=AppointmentAction.CREATE,
                reason_code=None,
                comment=None,
                occurred_at=AT0 - timedelta(minutes=10),
                actor_kind=ActorKind.USER,
                actor_ref="1",
            ),
            StatusChange(
                from_status=AppointmentStatus.REQUESTED,
                to_status=AppointmentStatus.CONFIRMED,
                action=AppointmentAction.CONFIRM,
                reason_code=None,
                comment=None,
                occurred_at=AT0 - timedelta(minutes=5),
                actor_kind=ActorKind.USER,
                actor_ref="1",
            ),
        ),
        schedule_history=(),
    )
    values.update(overrides)
    return AppointmentDetailRow(**values)  # type: ignore[arg-type]


def test_get_appointment_hides_no_show_before_window() -> None:
    handler = GetAppointmentHandler(
        FakeUnitOfWork(),
        _catalog(),
        _DetailReads(_detail_row()),
    )
    early = handler(
        GetAppointment(
            number="APT-26-10401",
            scope=STAFF,
            features=_features("mark_no_show", "check_in", "revert_status"),
            now=AT0 + timedelta(minutes=5),
        )
    )
    assert "mark_no_show" not in early.allowed_actions
    assert early.revert_to == "requested"
    assert early.site_late_tolerance_minutes == 10
    assert early.site_no_show_after_minutes == 20

    late = handler(
        GetAppointment(
            number="APT-26-10401",
            scope=STAFF,
            features=_features("mark_no_show", "check_in", "revert_status"),
            now=AT0 + timedelta(minutes=25),
        )
    )
    assert "mark_no_show" in late.allowed_actions


def test_dock_options_purpose_dock_in() -> None:
    repo, arrived = _advance_to_arrived("APT-26-10501")
    DockInAppointmentHandler(FakeUnitOfWork(), repo, _catalog())(
        DockInAppointment(
            number="APT-26-10501",
            dock_id=1,
            comment=None,
            expected_version=arrived.version,
            actor_user_id=7,
            scope=STAFF,
            features=_features("dock_in"),
            now=NOW,
        )
    )
    other, c2 = make_request(number="APT-26-10502", suggested_dock_id=2)
    other_arr, _ = other.confirm(
        suggested_dock_id=2,
        at=NOW,
        actor_kind=ActorKind.USER,
        actor_ref="1",
    )
    other_arr, change = other_arr.check_in(
        at=NOW + timedelta(minutes=1),
        actor_kind=ActorKind.USER,
        actor_ref="1",
        late_tolerance_minutes=60,
    )
    repo.add(other_arr, change)
    # Reserva solapada (informativa): no bloquea available en dock_in.
    repo.booked.append(
        BookedSlot(
            dock_id=2,
            slot=other_arr.slot,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-10599",
        )
    )
    options = GetDockOptionsHandler(FakeUnitOfWork(), _catalog(), repo)(
        GetDockOptions(
            number="APT-26-10502",
            start_at=None,
            duration_minutes=None,
            scope=STAFF,
            features=_features("dock_in"),
            now=NOW + timedelta(minutes=2),
            purpose="dock_in",
        )
    )
    by_id = {row.dock_id: row for row in options}
    assert by_id[1].available is False
    assert by_id[1].busy_with == "APT-26-10501"
    assert by_id[2].available is True
    assert by_id[2].next_reserved is not None
    assert by_id[2].next_reserved.number == "APT-26-10599"
    assert 9 in by_id  # ramp elegible
