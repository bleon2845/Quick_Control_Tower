"""Casos de uso de oficina YMS: approve/reject/cancel/reschedule/modify/dock-options."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest

from qct.modules.yms.application.commands.approve_appointment import (
    ApproveAppointment,
    ApproveAppointmentHandler,
)
from qct.modules.yms.application.commands.cancel_appointment import (
    CancelAppointment,
    CancelAppointmentHandler,
)
from qct.modules.yms.application.commands.modify_appointment import (
    ModifyAppointment,
    ModifyAppointmentHandler,
)
from qct.modules.yms.application.commands.reject_appointment import (
    RejectAppointment,
    RejectAppointmentHandler,
)
from qct.modules.yms.application.commands.reschedule_appointment import (
    RescheduleAppointment,
    RescheduleAppointmentHandler,
)
from qct.modules.yms.application.dto import (
    AppointmentDetailRow,
    ReasonCodeRow,
    SiteClosureRow,
)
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
from qct.modules.yms.domain.cargo import MaterialType, ReceivingType
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Direction, DockDirection
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    DockNotAvailable,
    DockNotFound,
    InvalidSlot,
    InvalidTransition,
    OutsideOperatingWindow,
    ReasonRequired,
    SiteClosed,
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

# Acciones posteriores al evento de creación (AT0 = 15:00 UTC), alineadas a 15 min.
NOW = AT0 + timedelta(minutes=15)
NEW_START = AT0 + timedelta(hours=2)  # 17:00 UTC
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


def _reason(action: str, code: str = "capacity", *, active: bool = True) -> ReasonCodeRow:
    return ReasonCodeRow(
        action=action,
        code=code,
        label_en=code,
        label_es=code,
        sort_order=1,
        is_active=active,
    )


def _catalog(**overrides: object) -> FakeCatalog:
    values: dict[str, object] = dict(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock(), sample_dock(dock_id=2)],
        windows=[weekday_window(1, 3)],
        clients_rows=[sample_client()],
        reasons=[
            _reason("reject"),
            _reason("reject", "other"),
            _reason("cancel"),
            _reason("cancel", "other"),
            _reason("reschedule"),
            _reason("reschedule", "other"),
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
    return repo


# --- Approve ---


def test_approve_happy_path() -> None:
    requested, change = make_request(number="APT-26-01001")
    repo = _repo_with((requested, change))
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    handler(
        ApproveAppointment(
            number="APT-26-01001",
            suggested_dock_id=1,
            comment="ok",
            expected_version=1,
            actor_user_id=7,
            scope=STAFF,
            features=_features("approve"),
            now=NOW,
        )
    )
    updated = repo.by_number["APT-26-01001"]
    assert updated.status is AppointmentStatus.CONFIRMED
    assert updated.suggested_dock_id == 1


def test_approve_invalid_status() -> None:
    confirmed, change = make_confirmed(number="APT-26-01002")
    repo = _repo_with((confirmed, change))
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(InvalidTransition):
        handler(
            ApproveAppointment(
                number="APT-26-01002",
                suggested_dock_id=1,
                comment=None,
                expected_version=confirmed.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("approve"),
                now=NOW,
            )
        )


def test_approve_without_feature() -> None:
    requested, change = make_request(number="APT-26-01003")
    repo = _repo_with((requested, change))
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsForbidden):
        handler(
            ApproveAppointment(
                number="APT-26-01003",
                suggested_dock_id=1,
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features(),
                now=NOW,
            )
        )


def test_approve_other_client_is_404() -> None:
    requested, change = make_request(number="APT-26-01004", client_id=99)
    repo = _repo_with((requested, change))
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(AppointmentNotFound):
        handler(
            ApproveAppointment(
                number="APT-26-01004",
                suggested_dock_id=1,
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=CLIENT,
                features=_features("approve"),
                now=NOW,
            )
        )


def test_approve_stale_version() -> None:
    requested, change = make_request(number="APT-26-01005")
    repo = _repo_with((requested, change))
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(VersionConflict):
        handler(
            ApproveAppointment(
                number="APT-26-01005",
                suggested_dock_id=1,
                comment=None,
                expected_version=9,
                actor_user_id=7,
                scope=STAFF,
                features=_features("approve"),
                now=NOW,
            )
        )


def test_approve_dock_other_site_404() -> None:
    requested, change = make_request(number="APT-26-01006")
    repo = _repo_with((requested, change))
    repo.docks[9] = make_dock(dock_id=9)
    repo.docks[9] = replace(repo.docks[9], site_id=99)
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(DockNotFound):
        handler(
            ApproveAppointment(
                number="APT-26-01006",
                suggested_dock_id=9,
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("approve"),
                now=NOW,
            )
        )


def test_approve_dock_wrong_direction_422() -> None:
    requested, change = make_request(number="APT-26-01007")
    repo = _repo_with((requested, change))
    repo.docks[1] = make_dock(dock_id=1, direction=DockDirection.OUTBOUND)
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsError, match="cannot serve"):
        handler(
            ApproveAppointment(
                number="APT-26-01007",
                suggested_dock_id=1,
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("approve"),
                now=NOW,
            )
        )


def test_approve_dock_busy_409() -> None:
    requested, change = make_request(number="APT-26-01008")
    repo = _repo_with((requested, change))
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=requested.slot,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-09999",
        )
    )
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(DockNotAvailable, match="APT-26-09999"):
        handler(
            ApproveAppointment(
                number="APT-26-01008",
                suggested_dock_id=1,
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("approve"),
                now=NOW,
            )
        )


def test_approve_inactive_dock_is_422() -> None:
    """Inactive dock → can_serve False → YmsError (HTTP 422 via _map_error)."""
    requested, change = make_request(number="APT-26-01009")
    repo = _repo_with((requested, change))
    repo.docks[1] = replace(make_dock(dock_id=1), is_active=False)
    handler = ApproveAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsError, match="cannot serve"):
        handler(
            ApproveAppointment(
                number="APT-26-01009",
                suggested_dock_id=1,
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("approve"),
                now=NOW,
            )
        )


# --- Reject ---


def test_reject_happy_and_guards() -> None:
    requested, change = make_request(number="APT-26-02001")
    confirmed, c2 = make_confirmed(number="APT-26-02002")
    other, c3 = make_request(number="APT-26-02003", client_id=99)
    repo = _repo_with((requested, change), (confirmed, c2), (other, c3))
    catalog = _catalog()
    handler = RejectAppointmentHandler(FakeUnitOfWork(), repo, catalog)

    handler(
        RejectAppointment(
            number="APT-26-02001",
            reason_code="capacity",
            comment=None,
            expected_version=1,
            actor_user_id=7,
            scope=STAFF,
            features=_features("reject"),
            now=NOW,
        )
    )
    assert repo.by_number["APT-26-02001"].status is AppointmentStatus.REJECTED

    with pytest.raises(InvalidTransition):
        handler(
            RejectAppointment(
                number="APT-26-02002",
                reason_code="capacity",
                comment=None,
                expected_version=confirmed.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reject"),
                now=NOW,
            )
        )
    with pytest.raises(YmsForbidden):
        handler(
            RejectAppointment(
                number="APT-26-02001",
                reason_code="capacity",
                comment=None,
                expected_version=2,
                actor_user_id=7,
                scope=STAFF,
                features=_features(),
                now=NOW,
            )
        )
    with pytest.raises(AppointmentNotFound):
        handler(
            RejectAppointment(
                number="APT-26-02003",
                reason_code="capacity",
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=CLIENT,
                features=_features("reject"),
                now=NOW,
            )
        )
    with pytest.raises(VersionConflict):
        handler(
            RejectAppointment(
                number="APT-26-02001",
                reason_code="capacity",
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reject"),
                now=NOW,
            )
        )


def test_reject_unknown_and_other_without_comment() -> None:
    requested, change = make_request(number="APT-26-02010")
    repo = _repo_with((requested, change))
    handler = RejectAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsError, match="unknown or inactive"):
        handler(
            RejectAppointment(
                number="APT-26-02010",
                reason_code="nope",
                comment=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reject"),
                now=NOW,
            )
        )
    with pytest.raises(ReasonRequired):
        handler(
            RejectAppointment(
                number="APT-26-02010",
                reason_code="other",
                comment="  ",
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reject"),
                now=NOW,
            )
        )


# --- Cancel reasons ---


def test_cancel_unknown_and_other_without_comment() -> None:
    requested, change = make_request(number="APT-26-03001")
    repo = _repo_with((requested, change))
    handler = CancelAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsError, match="unknown or inactive"):
        handler(
            CancelAppointment(
                number="APT-26-03001",
                expected_version=1,
                reason_code="missing",
                comment=None,
                actor_user_id=7,
                scope=STAFF,
                features=_features("cancel"),
                now=NOW,
            )
        )
    with pytest.raises(ReasonRequired):
        handler(
            CancelAppointment(
                number="APT-26-03001",
                expected_version=1,
                reason_code="other",
                comment=None,
                actor_user_id=7,
                scope=STAFF,
                features=_features("cancel"),
                now=NOW,
            )
        )


# --- Reschedule ---


def test_reschedule_requested_keeps_free_dock() -> None:
    requested, change = make_request(number="APT-26-04001", suggested_dock_id=1)
    repo = _repo_with((requested, change))
    handler = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    handler(
        RescheduleAppointment(
            number="APT-26-04001",
            start_at=NEW_START,
            duration_minutes=60,
            reason_code="capacity",
            comment=None,
            suggested_dock_id=None,
            expected_version=1,
            actor_user_id=7,
            scope=STAFF,
            features=_features("reschedule"),
            now=NOW,
        )
    )
    updated = repo.by_number["APT-26-04001"]
    assert updated.slot.start_utc == NEW_START
    assert updated.suggested_dock_id == 1
    assert updated.reschedule_count == 1


def test_reschedule_requested_picks_another_when_busy() -> None:
    requested, change = make_request(number="APT-26-04006", suggested_dock_id=1)
    repo = _repo_with((requested, change))
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=make_slot(NEW_START),
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-08881",
        )
    )
    handler = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    handler(
        RescheduleAppointment(
            number="APT-26-04006",
            start_at=NEW_START,
            duration_minutes=60,
            reason_code="capacity",
            comment=None,
            suggested_dock_id=None,
            expected_version=1,
            actor_user_id=7,
            scope=STAFF,
            features=_features("reschedule"),
            now=NOW,
        )
    )
    updated = repo.by_number["APT-26-04006"]
    assert updated.suggested_dock_id == 2


def test_reschedule_requested_validates_explicit_dock() -> None:
    requested, change = make_request(number="APT-26-04007", suggested_dock_id=1)
    repo = _repo_with((requested, change))
    handler = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    handler(
        RescheduleAppointment(
            number="APT-26-04007",
            start_at=NEW_START,
            duration_minutes=60,
            reason_code="capacity",
            comment=None,
            suggested_dock_id=2,
            expected_version=1,
            actor_user_id=7,
            scope=STAFF,
            features=_features("reschedule"),
            now=NOW,
        )
    )
    assert repo.by_number["APT-26-04007"].suggested_dock_id == 2

    repo.booked.append(
        BookedSlot(
            dock_id=2,
            slot=make_slot(NEW_START + timedelta(hours=1)),
            status=AppointmentStatus.REQUESTED,
            appointment_number="APT-26-08882",
        )
    )
    with pytest.raises(DockNotAvailable, match="APT-26-08882"):
        handler(
            RescheduleAppointment(
                number="APT-26-04007",
                start_at=NEW_START + timedelta(hours=1),
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=2,
                expected_version=2,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )


def test_reschedule_guards() -> None:
    requested, change = make_request(number="APT-26-04002")
    other, c2 = make_request(number="APT-26-04003", client_id=99)
    rejected, change_r = make_request(number="APT-26-04005")
    rejected, change_r = rejected.reject(
        reason_code="capacity",
        comment=None,
        at=NOW,
        actor_kind=ActorKind.USER,
        actor_ref="1",
    )
    repo = _repo_with((requested, change), (other, c2), (rejected, change_r))
    handler = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(InvalidTransition):
        handler(
            RescheduleAppointment(
                number="APT-26-04005",
                start_at=NEW_START,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=rejected.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )
    with pytest.raises(YmsForbidden):
        handler(
            RescheduleAppointment(
                number="APT-26-04002",
                start_at=NEW_START,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features(),
                now=NOW,
            )
        )
    with pytest.raises(AppointmentNotFound):
        handler(
            RescheduleAppointment(
                number="APT-26-04003",
                start_at=NEW_START,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=1,
                actor_user_id=7,
                scope=CLIENT,
                features=_features("reschedule"),
                now=NOW,
            )
        )
    with pytest.raises(VersionConflict):
        handler(
            RescheduleAppointment(
                number="APT-26-04002",
                start_at=NEW_START,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=9,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )


def test_reschedule_slot_validations() -> None:
    requested, change = make_request(number="APT-26-04010")
    repo = _repo_with((requested, change))
    closed_catalog = _catalog(
        closures_rows=[
            SiteClosureRow(
                id=1,
                site_id=1,
                closed_on=date(2026, 12, 4),
                reason="holiday",
                source="manual",
                created_at=NOW,
                created_by="1",
            )
        ]
    )
    open_catalog = _catalog()
    handler_open = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, open_catalog)
    handler_closed = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, closed_catalog)

    with pytest.raises(InvalidSlot, match="past"):
        handler_open(
            RescheduleAppointment(
                number="APT-26-04010",
                start_at=AT0 - timedelta(hours=2),
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )
    # Thursday window 06-18 ET; 22:30 UTC is 17:30 ET, +60m ends at 18:30 → fuera.
    late = datetime(2026, 12, 3, 22, 30, tzinfo=timezone.utc)
    with pytest.raises(OutsideOperatingWindow):
        handler_open(
            RescheduleAppointment(
                number="APT-26-04010",
                start_at=late,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )
    with pytest.raises(SiteClosed):
        handler_closed(
            RescheduleAppointment(
                number="APT-26-04010",
                start_at=datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc),
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )
    # Mismo slot: now = AT0 para que el inicio actual no sea «pasado».
    with pytest.raises(InvalidSlot, match="different slot"):
        handler_open(
            RescheduleAppointment(
                number="APT-26-04010",
                start_at=requested.slot.start_utc,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=AT0,
            )
        )


def test_reschedule_confirmed_inactive_dock_requires_another() -> None:
    """Confirmed: can_serve se valida también si se conserva el muelle actual → 422."""
    confirmed, change = make_confirmed(number="APT-26-04021", suggested_dock_id=1)
    repo = _repo_with((confirmed, change))
    repo.docks[1] = replace(make_dock(dock_id=1), is_active=False)
    handler = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsError, match="choose another dock"):
        handler(
            RescheduleAppointment(
                number="APT-26-04021",
                start_at=NEW_START,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=confirmed.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )


def test_reschedule_confirmed_busy_dock() -> None:
    confirmed, change = make_confirmed(number="APT-26-04020", suggested_dock_id=1)
    repo = _repo_with((confirmed, change))
    new_slot = make_slot(NEW_START)
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=new_slot,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-08888",
        )
    )
    handler = RescheduleAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(DockNotAvailable, match="APT-26-08888"):
        handler(
            RescheduleAppointment(
                number="APT-26-04020",
                start_at=NEW_START,
                duration_minutes=60,
                reason_code="capacity",
                comment=None,
                suggested_dock_id=None,
                expected_version=confirmed.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("reschedule"),
                now=NOW,
            )
        )


# --- Modify ---


def test_modify_unset_vs_null_and_guards() -> None:
    requested, change = make_request(number="APT-26-05001")
    requested = replace(
        requested,
        carrier="Old",
        notes="keep",
        material_type=MaterialType.PALLETS,
        expected_pallets=10,
        receiving_type=ReceivingType.NORMAL,
    )
    repo = _repo_with((requested, change))
    handler = ModifyAppointmentHandler(FakeUnitOfWork(), repo, _catalog())

    handler(
        ModifyAppointment(
            number="APT-26-05001",
            expected_version=1,
            actor_user_id=7,
            scope=STAFF,
            features=_features("modify"),
            now=NOW,
            fields_set=frozenset({"carrier", "notes"}),
            carrier=None,
            notes="keep",
        )
    )
    updated = repo.by_number["APT-26-05001"]
    assert updated.carrier is None
    assert updated.notes == "keep"

    with pytest.raises(YmsError, match="at least one field"):
        handler(
            ModifyAppointment(
                number="APT-26-05001",
                expected_version=updated.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("modify"),
                now=NOW,
                fields_set=frozenset(),
            )
        )
    with pytest.raises(YmsForbidden):
        handler(
            ModifyAppointment(
                number="APT-26-05001",
                expected_version=updated.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features(),
                now=NOW,
                fields_set=frozenset({"carrier"}),
                carrier="X",
            )
        )
    with pytest.raises(AppointmentNotFound):
        other, c2 = make_request(number="APT-26-05002", client_id=99)
        repo.add(other, c2)
        handler(
            ModifyAppointment(
                number="APT-26-05002",
                expected_version=1,
                actor_user_id=7,
                scope=CLIENT,
                features=_features("modify"),
                now=NOW,
                fields_set=frozenset({"carrier"}),
                carrier="X",
            )
        )
    with pytest.raises(VersionConflict):
        handler(
            ModifyAppointment(
                number="APT-26-05001",
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("modify"),
                now=NOW,
                fields_set=frozenset({"carrier"}),
                carrier="X",
            )
        )


def test_modify_quantity_on_return_422() -> None:
    requested, change = make_request(number="APT-26-05010")
    requested = replace(
        requested,
        receiving_type=ReceivingType.RETURN,
        material_type=None,
        expected_pallets=None,
    )
    repo = _repo_with((requested, change))
    handler = ModifyAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(YmsError, match="quantity does not apply"):
        handler(
            ModifyAppointment(
                number="APT-26-05010",
                expected_version=1,
                actor_user_id=7,
                scope=STAFF,
                features=_features("modify"),
                now=NOW,
                fields_set=frozenset({"quantity"}),
                quantity=5,
            )
        )


def test_modify_invalid_status() -> None:
    rejected, change = make_request(number="APT-26-05020")
    rejected, change = rejected.reject(
        reason_code="capacity",
        comment=None,
        at=NOW,
        actor_kind=ActorKind.USER,
        actor_ref="1",
    )
    repo = _repo_with((rejected, change))
    handler = ModifyAppointmentHandler(FakeUnitOfWork(), repo, _catalog())
    with pytest.raises(InvalidTransition):
        handler(
            ModifyAppointment(
                number="APT-26-05020",
                expected_version=rejected.version,
                actor_user_id=7,
                scope=STAFF,
                features=_features("modify"),
                now=NOW,
                fields_set=frozenset({"carrier"}),
                carrier="X",
            )
        )


# --- GetAppointment client actions ---


class _DetailReads:
    def __init__(self, row: AppointmentDetailRow) -> None:
        self.row = row

    def detail(self, number: str, client_id: int | None = None) -> AppointmentDetailRow | None:
        if number != self.row.number:
            return None
        if client_id is not None and client_id != self.row.client_id:
            return None
        return self.row


def _detail_row(
    *,
    number: str = "APT-26-06001",
    status: AppointmentStatus = AppointmentStatus.REQUESTED,
    client_id: int = 10,
) -> AppointmentDetailRow:
    return AppointmentDetailRow(
        number=number,
        status=status,
        site_id=1,
        client_id=client_id,
        client_shortname="LANDERS",
        client_name="Landers",
        direction=Direction.INBOUND,
        start_at=NOW + timedelta(hours=1),
        end_at=NOW + timedelta(hours=2),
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
        version=1,
        status_history=(
            StatusChange(
                from_status=None,
                to_status=status,
                action=AppointmentAction.CREATE,
                reason_code=None,
                comment=None,
                occurred_at=NOW,
                actor_kind=ActorKind.USER,
                actor_ref="1",
            ),
        ),
        schedule_history=(),
    )


def test_client_allowed_actions_only_cancel_when_requested() -> None:
    catalog = _catalog()
    handler = GetAppointmentHandler(
        FakeUnitOfWork(), catalog, _DetailReads(_detail_row())
    )
    result = handler(
        GetAppointment(
            number="APT-26-06001",
            scope=CLIENT,
            features=_features("cancel"),
            now=NOW,
        )
    )
    assert result.allowed_actions == ("cancel",)

    confirmed_handler = GetAppointmentHandler(
        FakeUnitOfWork(),
        catalog,
        _DetailReads(_detail_row(status=AppointmentStatus.CONFIRMED)),
    )
    confirmed = confirmed_handler(
        GetAppointment(
            number="APT-26-06001",
            scope=CLIENT,
            features=_features("cancel", "approve"),
            now=NOW,
        )
    )
    assert confirmed.allowed_actions == ()


# --- Dock options ---


def test_dock_options_ignores_own_appointment() -> None:
    confirmed, change = make_confirmed(number="APT-26-07001", suggested_dock_id=1)
    repo = _repo_with((confirmed, change))
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=confirmed.slot,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-07001",
        )
    )
    repo.booked.append(
        BookedSlot(
            dock_id=2,
            slot=confirmed.slot,
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-07002",
        )
    )
    catalog = _catalog()
    handler = GetDockOptionsHandler(FakeUnitOfWork(), catalog, repo)
    options = handler(
        GetDockOptions(
            number="APT-26-07001",
            start_at=None,
            duration_minutes=None,
            scope=STAFF,
            features=_features("approve"),
            now=NOW,
        )
    )
    by_id = {row.dock_id: row for row in options}
    assert by_id[1].available is True
    assert by_id[1].busy_with is None
    assert by_id[2].available is False
    assert by_id[2].busy_with == "APT-26-07002"

    with pytest.raises(YmsForbidden):
        handler(
            GetDockOptions(
                number="APT-26-07001",
                start_at=None,
                duration_minutes=None,
                scope=CLIENT,
                features=_features("approve"),
                now=NOW,
            )
        )
