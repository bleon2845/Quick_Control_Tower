"""live_on_site / is_today / over_time independiente del día."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from qct.modules.yms.application.dto import BoardAppointmentRow
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard, GetDockBoardHandler
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.appointment import AppointmentSource
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.dock_live import DockLiveState
from qct.modules.yms.domain.status import AppointmentStatus
from tests.unit.yms.fakes import (
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)

NOW = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)  # Thu 10:00 ET


def _row(
    number: str,
    status: AppointmentStatus,
    start: datetime,
    *,
    dock_id: int | None = 1,
    minutes: int = 60,
    docked_at: datetime | None = None,
    client_id: int = 10,
    client_shortname: str = "LANDERS",
    client_name: str = "Landers",
) -> BoardAppointmentRow:
    return BoardAppointmentRow(
        number=number,
        status=status,
        start_at=start,
        end_at=start + timedelta(minutes=minutes),
        suggested_dock_id=dock_id,
        dock_id=dock_id if status is AppointmentStatus.AT_DOCK else None,
        client_id=client_id,
        client_shortname=client_shortname,
        client_name=client_name,
        references=(),
        reschedule_count=0,
        arrived_late=False,
        arrived_at=None,
        docked_at=docked_at,
        completed_at=None,
        direction=Direction.INBOUND,
        source=AppointmentSource.MANUAL,
    )


class FakeApptReads:
    def __init__(self, day_rows: tuple[BoardAppointmentRow, ...], live: tuple[BoardAppointmentRow, ...]) -> None:
        self._day = day_rows
        self._live = live

    def board(self, site_id: int, day_start_utc, day_end_utc, client_id):
        del site_id, day_start_utc, day_end_utc
        if client_id is None:
            return self._day
        return tuple(row for row in self._day if row.client_id == client_id)

    def live_on_site(self, site_id: int, now: datetime):
        del site_id, now
        return self._live

    def detail(self, number: str, client_id: int | None):
        del number, client_id
        return None


def test_overtime_from_yesterday_shows_today_and_not_is_today_tomorrow() -> None:
    yesterday_start = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
    live = (
        _row(
            "APT-26-00090",
            AppointmentStatus.AT_DOCK,
            yesterday_start,
            dock_id=1,
            docked_at=yesterday_start,
        ),
    )
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3), weekday_window(1, 4)],
        clients_rows=[sample_client()],
    )
    handler = GetDockBoardHandler(FakeUnitOfWork(), catalog, FakeApptReads((), live))
    today = GetDockBoard(
        site_id=1,
        day=date(2026, 12, 4),
        scope=ClientScope(False, None, None),
        now=NOW,
    )
    board_today = handler(today)
    assert board_today.is_today is True
    assert board_today.docks[0].live_state is DockLiveState.OVER_TIME
    assert board_today.kpis.over_time_count == 1
    assert board_today.docks[0].current_appointment is not None
    assert board_today.docks[0].current_appointment.number == "APT-26-00090"
    assert board_today.kpis.at_dock_now == 1

    tomorrow = GetDockBoard(
        site_id=1,
        day=date(2026, 12, 5),
        scope=ClientScope(False, None, None),
        now=NOW,
    )
    board_tomorrow = handler(tomorrow)
    assert board_tomorrow.is_today is False
    assert board_tomorrow.docks[0].live_state is DockLiveState.OVER_TIME
    assert board_tomorrow.kpis.over_time_count == 1
    assert board_tomorrow.docks[0].current_appointment is not None
    assert board_tomorrow.kpis.at_dock_now == 0


def test_at_dock_from_yesterday_sets_current_appointment_and_kpi() -> None:
    # Cita de ayer aún dentro de su slot relativo a NOW → in_operation (no overtime).
    start = NOW - timedelta(minutes=30)
    live = (
        _row(
            "APT-26-00091",
            AppointmentStatus.AT_DOCK,
            start,
            dock_id=1,
            minutes=120,
            docked_at=start,
        ),
    )
    # Marca la cita como de "ayer" en el sentido de que no está en day rows.
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3), weekday_window(1, 4)],
        clients_rows=[sample_client()],
    )
    handler = GetDockBoardHandler(FakeUnitOfWork(), catalog, FakeApptReads((), live))
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 4),
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    dock = board.docks[0]
    assert dock.live_state is DockLiveState.IN_OPERATION
    assert dock.current_number == "APT-26-00091"
    assert dock.current_appointment is not None
    assert dock.current_appointment.number == "APT-26-00091"
    assert dock.appointments == ()
    assert board.kpis.at_dock_now == 1


def test_free_dock_next_number_from_upcoming_confirmed() -> None:
    upcoming = _row(
        "APT-26-00100",
        AppointmentStatus.CONFIRMED,
        NOW + timedelta(hours=3),
        dock_id=1,
    )
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3), weekday_window(1, 4)],
        clients_rows=[sample_client()],
    )
    handler = GetDockBoardHandler(
        FakeUnitOfWork(), catalog, FakeApptReads((), (upcoming,))
    )
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 4),
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert board.docks[0].live_state is DockLiveState.FREE
    assert board.docks[0].next_number == "APT-26-00100"


def test_client_over_time_count_only_own_appointments() -> None:
    overtime_b = _row(
        "APT-26-00110",
        AppointmentStatus.AT_DOCK,
        NOW - timedelta(hours=2),
        dock_id=1,
        docked_at=NOW - timedelta(hours=2),
        client_id=20,
        client_shortname="INCAMETAL",
        client_name="Incametal",
    )
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[sample_dock()],
        windows=[weekday_window(1, 3), weekday_window(1, 4)],
        clients_rows=[sample_client(), sample_client(client_id=20, shortname="INCAMETAL")],
    )
    handler = GetDockBoardHandler(
        FakeUnitOfWork(), catalog, FakeApptReads((), (overtime_b,))
    )
    client_a = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 4),
            scope=ClientScope(True, 10, sample_client()),
            now=NOW,
        )
    )
    assert client_a.kpis.over_time_count == 0

    staff = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 4),
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert staff.kpis.over_time_count == 1
