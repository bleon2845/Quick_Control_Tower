"""Cierres de sitio, DockKind y available_starts con rampa."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from qct.modules.yms.domain.available_slots import available_starts
from qct.modules.yms.domain.dock import DockKind
from qct.modules.yms.domain.errors import SiteClosed
from qct.modules.yms.domain.operating_window import OperatingWindow, day_operating_bounds
from qct.modules.yms.domain.site_closure import SiteClosure, ensure_site_open
from tests.unit.yms.conftest_helpers import make_dock

TZ = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)  # jueves 10:00 ET


def test_ensure_site_open_raises_with_reason() -> None:
    day = date(2026, 12, 25)
    closures = (SiteClosure(closed_on=day, reason="Christmas Day"),)
    with pytest.raises(SiteClosed, match="Site closed on 2026-12-25: Christmas Day"):
        ensure_site_open(day, closures)
    ensure_site_open(date(2026, 12, 24), closures)


def test_day_operating_bounds_none_on_closure() -> None:
    day = date(2026, 12, 3)  # Thursday
    windows = (OperatingWindow(3, time(8, 0), time(15, 0)),)
    closures = (SiteClosure(closed_on=day, reason="Holiday"),)
    assert day_operating_bounds(day, windows, TZ, closures) == (None, None)
    start, end = day_operating_bounds(day, windows, TZ, ())
    assert start is not None and end is not None


def test_available_starts_empty_on_holiday() -> None:
    day = date(2026, 12, 3)
    windows = (OperatingWindow(3, time(8, 0), time(15, 0)),)
    docks = (make_dock(dock_id=1), make_dock(dock_id=99, kind=DockKind.RAMP))
    closures = (SiteClosure(closed_on=day, reason="US holiday"),)
    starts = available_starts(
        windows, docks, (), day, 60, TZ, NOW, closures=closures, allow_ramp_only=True
    )
    assert starts == ()


def test_ramp_does_not_enable_slots_for_requests() -> None:
    """Sin muelle libre, la rampa sola no genera inicios (solicitudes / cliente)."""
    day = date(2026, 12, 3)
    windows = (OperatingWindow(3, time(8, 0), time(15, 0)),)
    ramp = make_dock(dock_id=99, kind=DockKind.RAMP)
    starts = available_starts(
        windows, (ramp,), (), day, 60, TZ, NOW, allow_ramp_only=False
    )
    assert starts == ()


def test_ramp_enables_starts_for_staff_confirmed() -> None:
    day = date(2026, 12, 3)
    windows = (OperatingWindow(3, time(8, 0), time(15, 0)),)
    ramp = make_dock(dock_id=99, kind=DockKind.RAMP)
    starts = available_starts(
        windows, (ramp,), (), day, 60, TZ, NOW, allow_ramp_only=True
    )
    assert starts
    assert all(item.dock_ids == () for item in starts)
    assert all(item.ramp_ids == (99,) for item in starts)


def test_available_starts_splits_dock_and_ramp_ids() -> None:
    day = date(2026, 12, 3)
    windows = (OperatingWindow(3, time(8, 0), time(15, 0)),)
    docks = (
        make_dock(dock_id=1),
        make_dock(dock_id=2),
        make_dock(dock_id=99, kind=DockKind.RAMP),
    )
    starts = available_starts(
        windows, docks, (), day, 60, TZ, NOW, allow_ramp_only=True
    )
    assert starts
    first = starts[0]
    assert first.dock_ids == (1, 2)
    assert first.ramp_ids == (99,)
    assert first.start_utc >= NOW
    assert first.start_utc + timedelta(minutes=60) <= datetime(
        2026, 12, 3, 20, 0, tzinfo=timezone.utc
    )
