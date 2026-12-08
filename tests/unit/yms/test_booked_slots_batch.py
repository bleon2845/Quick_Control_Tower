"""Una sola consulta de franjas ocupadas por sitio/ventana."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.queries.get_available_ends import (
    GetAvailableEnds,
    GetAvailableEndsHandler,
)
from qct.modules.yms.application.queries.get_available_slots import (
    GetAvailableSlots,
    GetAvailableSlotsHandler,
)
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.conflicts import BookedSlot
from qct.modules.yms.domain.dock import DockKind
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentStatus
from tests.unit.yms.fakes import (
    FakeAppointmentRepo,
    FakeCatalog,
    FakeUnitOfWork,
    sample_dock,
    sample_site,
    weekday_window,
)

TZ = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
DAY = date(2026, 12, 3)
START = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)


def _catalog() -> FakeCatalog:
    return FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=[
            sample_dock(dock_id=1),
            sample_dock(dock_id=2),
            sample_dock(dock_id=3, kind=DockKind.RAMP),
        ],
        windows=[weekday_window(site_id=1, weekday=3, opens="08:00", closes="15:00")],
    )


def _booked() -> list[BookedSlot]:
    return [
        BookedSlot(
            dock_id=1,
            slot=Slot(start_utc=START, end_utc=START + timedelta(hours=1)),
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-01001",
        ),
        BookedSlot(
            dock_id=2,
            slot=Slot(
                start_utc=START + timedelta(hours=1),
                end_utc=START + timedelta(hours=2),
            ),
            status=AppointmentStatus.CONFIRMED,
            appointment_number="APT-26-01002",
        ),
    ]


def test_available_slots_queries_booked_once() -> None:
    repo = FakeAppointmentRepo(booked=_booked())
    handler = GetAvailableSlotsHandler(FakeUnitOfWork(), _catalog(), repo)
    first = handler(
        GetAvailableSlots(
            site_id=1,
            day=DAY,
            duration_minutes=30,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert repo.booked_slots_for_docks_calls == 1
    assert repo.booked_slots_calls == 0
    # Same data → identical second result with still one call per invocation.
    second = handler(
        GetAvailableSlots(
            site_id=1,
            day=DAY,
            duration_minutes=30,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert repo.booked_slots_for_docks_calls == 2
    assert [row.start_utc for row in first] == [row.start_utc for row in second]
    assert all(row.duration_minutes == 30 for row in first)


def test_available_ends_queries_booked_once() -> None:
    repo = FakeAppointmentRepo(booked=_booked())
    handler = GetAvailableEndsHandler(FakeUnitOfWork(), _catalog(), repo)
    first = handler(
        GetAvailableEnds(
            site_id=1,
            day=DAY,
            start_at=START,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert repo.booked_slots_for_docks_calls == 1
    second = handler(
        GetAvailableEnds(
            site_id=1,
            day=DAY,
            start_at=START,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert repo.booked_slots_for_docks_calls == 2
    assert first == second
