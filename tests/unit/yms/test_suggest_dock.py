"""Muelle sugerido automático al crear / reprogramar solicitudes."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import pytest

from qct.modules.yms.application.commands.request_appointment import (
    RequestAppointment,
    RequestAppointmentHandler,
)
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.application.suggest_dock import pick_suggested_dock
from qct.modules.yms.domain.appointment import AppointmentReference, ReferenceType
from qct.modules.yms.domain.cargo import ReceivingType
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Direction, DockDirection, DockKind
from qct.modules.yms.domain.errors import DirectionNotEnabled, DockNotAvailable
from qct.modules.yms.domain.status import AppointmentStatus
from tests.unit.yms.conftest_helpers import make_dock, make_slot
from tests.unit.yms.fakes import (
    FakeAppointmentRepo,
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)

NOW = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
START = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)


def _catalog(*docks) -> FakeCatalog:
    rows = list(docks) if docks else [sample_dock()]
    return FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=rows,
        windows=[weekday_window(1, 3)],
        clients_rows=[sample_client()],
    )


def _repo_with(*dock_ids: int) -> FakeAppointmentRepo:
    repo = FakeAppointmentRepo()
    for dock_id in dock_ids or (1,):
        repo.docks[dock_id] = make_dock(dock_id=dock_id)
    return repo


def _command(**overrides: object) -> RequestAppointment:
    values: dict[str, object] = dict(
        site_id=1,
        client_id=10,
        start_at=START,
        duration_minutes=60,
        references=(AppointmentReference(ReferenceType.ASN, "26000038"),),
        notify_emails=("ops@example.com",),
        notes=None,
        carrier=None,
        vehicle_type=None,
        container_or_trailer=None,
        plate=None,
        driver_name=None,
        driver_phone=None,
        receiving_type=ReceivingType.RETURN,
        material_type=None,
        quantity=None,
        direction=Direction.INBOUND,
        actor_user_id=7,
        scope=ClientScope(False, None, None),
        now=NOW,
    )
    values.update(overrides)
    return RequestAppointment(**values)  # type: ignore[arg-type]


def test_request_suggests_first_free_dock() -> None:
    catalog = _catalog(sample_dock(dock_id=1), sample_dock(dock_id=2))
    repo = _repo_with(1, 2)
    result = RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)(_command())
    assert result.suggested_dock_id == 1
    assert repo.locked == [1]


def test_request_skips_busy_inactive_and_wrong_direction() -> None:
    catalog = _catalog(
        sample_dock(dock_id=1),
        sample_dock(dock_id=2, active=False),
        sample_dock(dock_id=3, direction=DockDirection.OUTBOUND),
        sample_dock(dock_id=4),
    )
    repo = FakeAppointmentRepo()
    repo.docks[1] = make_dock(dock_id=1)
    repo.docks[2] = replace(make_dock(dock_id=2), is_active=False)
    repo.docks[3] = make_dock(dock_id=3, direction=DockDirection.OUTBOUND)
    repo.docks[4] = make_dock(dock_id=4)
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=make_slot(START),
            status=AppointmentStatus.REQUESTED,
            appointment_number="APT-26-09999",
        )
    )
    result = RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)(_command())
    assert result.suggested_dock_id == 4
    assert repo.locked == [1, 4]


def test_request_never_suggests_ramp() -> None:
    catalog = _catalog(
        sample_dock(dock_id=9, kind=DockKind.RAMP),
        sample_dock(dock_id=1),
    )
    repo = FakeAppointmentRepo()
    repo.docks[9] = make_dock(dock_id=9, kind=DockKind.RAMP)
    repo.docks[1] = make_dock(dock_id=1)
    result = RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)(_command())
    assert result.suggested_dock_id == 1
    assert 9 not in repo.locked


def test_request_no_dock_available() -> None:
    catalog = _catalog(sample_dock(dock_id=1), sample_dock(dock_id=2))
    repo = _repo_with(1, 2)
    slot = make_slot(START)
    for dock_id in (1, 2):
        repo.booked.append(
            BookedSlot(
                dock_id=dock_id,
                slot=slot,
                status=AppointmentStatus.CONFIRMED,
                appointment_number=f"APT-26-08{dock_id:03d}",
            )
        )
    with pytest.raises(DockNotAvailable) as exc_info:
        RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)(_command())
    assert exc_info.value.busy_with is None


def test_pick_suggested_dock_locks_one_at_a_time() -> None:
    catalog = _catalog(sample_dock(dock_id=1), sample_dock(dock_id=2))
    repo = _repo_with(1, 2)
    repo.booked.append(
        BookedSlot(
            dock_id=1,
            slot=make_slot(START),
            status=AppointmentStatus.REQUESTED,
            appointment_number="APT-26-07000",
        )
    )
    dock_id = pick_suggested_dock(
        repo,
        catalog,
        site_id=1,
        slot=make_slot(START),
        direction=Direction.INBOUND,
    )
    assert dock_id == 2
    assert repo.locked == [1, 2]


def test_outbound_rejected_before_dock_lock_when_all_busy() -> None:
    catalog = _catalog(sample_dock(dock_id=1), sample_dock(dock_id=2))
    repo = _repo_with(1, 2)
    slot = make_slot(START)
    for dock_id in (1, 2):
        repo.booked.append(
            BookedSlot(
                dock_id=dock_id,
                slot=slot,
                status=AppointmentStatus.CONFIRMED,
                appointment_number=f"APT-26-09{dock_id:03d}",
            )
        )
    with pytest.raises(DirectionNotEnabled):
        RequestAppointmentHandler(FakeUnitOfWork(), repo, catalog)(
            _command(direction=Direction.OUTBOUND)
        )
    assert repo.locked == []
