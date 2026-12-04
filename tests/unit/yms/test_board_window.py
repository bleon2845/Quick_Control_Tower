"""window_start_utc / window_end_utc en GetDockBoard."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import SiteClosureRow
from qct.modules.yms.application.queries.get_dock_board import GetDockBoard, GetDockBoardHandler
from qct.modules.yms.application.scope import ClientScope
from qct.modules.yms.domain.dock import DockKind
from qct.modules.yms.domain.operating_window import OperatingWindow, day_operating_bounds
from tests.unit.yms.fakes import (
    FakeCatalog,
    FakeUnitOfWork,
    sample_client,
    sample_dock,
    sample_site,
    weekday_window,
)
from tests.unit.yms.test_live_board import FakeApptReads

TZ = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)


def _handler(windows, *, closures=None, docks=None) -> GetDockBoardHandler:
    catalog = FakeCatalog(
        sites_rows=[sample_site()],
        docks_rows=list(docks) if docks is not None else [sample_dock()],
        windows=list(windows),
        closures_rows=list(closures or ()),
        clients_rows=[sample_client()],
    )
    return GetDockBoardHandler(FakeUnitOfWork(), catalog, FakeApptReads((), ()))


def test_board_window_normal_weekday() -> None:
    handler = _handler([weekday_window(1, 3)])  # Thursday
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 3),
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert board.window_start_utc == datetime(2026, 12, 3, 11, 0, tzinfo=timezone.utc)
    assert board.window_end_utc == datetime(2026, 12, 3, 23, 0, tzinfo=timezone.utc)


def test_board_window_closed_day() -> None:
    handler = _handler([weekday_window(1, 3)])
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 6),  # Sunday
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert board.window_start_utc is None
    assert board.window_end_utc is None


def test_board_window_dst_spring_forward() -> None:
    """8 Mar 2026: tras el salto, 06:00–18:00 locales son EDT (UTC−4)."""
    spring = date(2026, 3, 8)
    windows = (OperatingWindow(6, time(6, 0), time(18, 0)),)
    start, end = day_operating_bounds(spring, windows, TZ)
    assert start == datetime(2026, 3, 8, 10, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 3, 8, 22, 0, tzinfo=timezone.utc)
    assert end - start == timedelta(hours=12)

    handler = _handler([weekday_window(1, 6)])  # Sunday
    board = handler(
        GetDockBoard(
            site_id=1,
            day=spring,
            scope=ClientScope(False, None, None),
            now=datetime(2026, 3, 8, 15, 0, tzinfo=timezone.utc),
        )
    )
    assert board.window_start_utc == start
    assert board.window_end_utc == end


def test_board_holiday_closure_clears_window_and_sets_reason() -> None:
    day = date(2026, 12, 3)
    handler = _handler(
        [weekday_window(1, 3)],
        closures=[
            SiteClosureRow(
                site_id=1,
                closed_on=day,
                reason="Christmas observed",
                source="us_holiday",
            )
        ],
    )
    board = handler(
        GetDockBoard(
            site_id=1,
            day=day,
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert board.window_start_utc is None
    assert board.window_end_utc is None
    assert board.closure_reason == "Christmas observed"


def test_board_ramp_sorted_last_with_kind() -> None:
    handler = _handler(
        [weekday_window(1, 3)],
        docks=[
            sample_dock(dock_id=99, kind=DockKind.RAMP),
            sample_dock(dock_id=1),
            sample_dock(dock_id=2),
        ],
    )
    board = handler(
        GetDockBoard(
            site_id=1,
            day=date(2026, 12, 3),
            scope=ClientScope(False, None, None),
            now=NOW,
        )
    )
    assert [dock.kind for dock in board.docks] == [
        DockKind.DOCK,
        DockKind.DOCK,
        DockKind.RAMP,
    ]
    assert board.docks[-1].code.startswith("RAMP")
    assert board.closure_reason is None
