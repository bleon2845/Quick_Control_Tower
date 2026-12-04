"""dock_live_status, available_starts y board_kpis."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.available_slots import available_starts
from qct.modules.yms.domain.board_kpis import BoardAppointmentKpiInput, board_kpis
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection
from qct.modules.yms.domain.dock_live import DockAppointmentSnapshot, DockLiveState, dock_live_status
from qct.modules.yms.domain.operating_window import OperatingWindow
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentStatus
from tests.unit.yms.conftest_helpers import make_dock

TZ = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)  # 10:00 ET


def _snap(
    number: str,
    status: AppointmentStatus,
    start: datetime,
    minutes: int = 60,
    *,
    suggested: int | None = 1,
    dock_id: int | None = None,
    docked_at: datetime | None = None,
) -> DockAppointmentSnapshot:
    return DockAppointmentSnapshot(
        number=number,
        status=status,
        start_utc=start,
        end_utc=start + timedelta(minutes=minutes),
        suggested_dock_id=suggested,
        dock_id=dock_id,
        docked_at=docked_at,
    )


def test_dock_live_five_states() -> None:
    dock = make_dock()
    inactive = Dock(
        id=2, site_id=1, code="X", name="X", direction=DockDirection.INBOUND, is_active=False
    )
    assert (
        dock_live_status(inactive, (), NOW).state is DockLiveState.OUT_OF_SERVICE
    )

    at_dock = _snap(
        "A1",
        AppointmentStatus.AT_DOCK,
        NOW - timedelta(minutes=30),
        dock_id=1,
        docked_at=NOW - timedelta(minutes=20),
    )
    live = dock_live_status(dock, (at_dock,), NOW)
    assert live.state is DockLiveState.IN_OPERATION
    assert live.current_number == "A1"
    assert live.minutes_in_operation == 20

    overtime = _snap(
        "A2",
        AppointmentStatus.AT_DOCK,
        NOW - timedelta(hours=2),
        minutes=60,
        dock_id=1,
        docked_at=NOW - timedelta(hours=2),
    )
    assert dock_live_status(dock, (overtime,), NOW).state is DockLiveState.OVER_TIME

    reserved = _snap("A3", AppointmentStatus.CONFIRMED, NOW - timedelta(minutes=15))
    upcoming = _snap("A4", AppointmentStatus.CONFIRMED, NOW + timedelta(hours=3))
    reserved_live = dock_live_status(dock, (reserved, upcoming), NOW)
    assert reserved_live.state is DockLiveState.RESERVED
    assert reserved_live.next_number == "A4"

    free_live = dock_live_status(dock, (upcoming,), NOW)
    assert free_live.state is DockLiveState.FREE
    assert free_live.next_number == "A4"

    assert dock_live_status(dock, (), NOW).state is DockLiveState.FREE


def test_available_starts_filters_conflicts_inactive_past_and_dst() -> None:
    windows = (OperatingWindow(3, time(6, 0), time(18, 0)),)  # Thursday 2026-12-03
    docks = (
        make_dock(dock_id=1),
        make_dock(dock_id=2, direction=DockDirection.OUTBOUND),
        Dock(
            id=3,
            site_id=1,
            code="OFF",
            name="Off",
            direction=DockDirection.INBOUND,
            is_active=False,
        ),
    )
    day = date(2026, 12, 3)
    booked = (
        BookedSlot(
            dock_id=1,
            slot=Slot(start_utc=NOW, end_utc=NOW + timedelta(hours=1)),
            status=AppointmentStatus.CONFIRMED,
            appointment_number="X",
        ),
    )
    starts = available_starts(windows, docks, booked, day, 60, TZ, NOW)
    assert starts
    assert all(item.start_utc >= NOW for item in starts)
    # dock 1 ocupado en NOW→NOW+1h: el primer inicio libre es NOW+1h
    assert starts[0].start_utc == NOW + timedelta(hours=1)
    assert starts[0].dock_ids == (1,)
    for item in starts:
        assert 2 not in item.dock_ids
        assert 3 not in item.dock_ids

    # Past starts excluded when now is midday
    late_now = datetime(2026, 12, 3, 22, 0, tzinfo=timezone.utc)  # 17:00 ET
    late = available_starts(windows, docks, (), day, 60, TZ, late_now)
    assert all(item.start_utc >= late_now for item in late)

    # Spring-forward day (23 h): gap hour skipped via NonexistentLocalTime
    spring = date(2026, 3, 8)
    spring_windows = (OperatingWindow(6, time(1, 0), time(5, 0)),)
    spring_starts = available_starts(
        spring_windows,
        (make_dock(),),
        (),
        spring,
        60,
        TZ,
        datetime(2026, 3, 8, 5, 0, tzinfo=timezone.utc),
    )
    locals_ = [item.start_utc.astimezone(TZ).hour for item in spring_starts]
    assert 2 not in locals_


def test_board_kpis() -> None:
    now = NOW
    items = (
        BoardAppointmentKpiInput(AppointmentStatus.REQUESTED, now + timedelta(hours=1), False),
        BoardAppointmentKpiInput(AppointmentStatus.AT_DOCK, now + timedelta(minutes=30), True),
        BoardAppointmentKpiInput(AppointmentStatus.COMPLETED, now, False),
        BoardAppointmentKpiInput(AppointmentStatus.AT_DOCK, now - timedelta(hours=2), False),
    )
    kpis = board_kpis(items, now)
    assert kpis.appointments_today == 4
    assert kpis.pending_requests == 1
    assert kpis.at_dock_now == 2
    assert kpis.completed_today == 1
    assert kpis.late_count == 1
    assert kpis.over_time_count == 1
