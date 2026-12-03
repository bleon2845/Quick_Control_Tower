"""Slots, zona horaria y ventanas de operación."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from qct.modules.yms.domain.errors import InvalidSlot, NonexistentLocalTime, OutsideOperatingWindow
from qct.modules.yms.domain.operating_window import OperatingWindow, ensure_within_windows
from qct.modules.yms.domain.site_time import local_day_bounds, to_local, to_utc
from qct.modules.yms.domain.slot import SLOT_STEP_MINUTES, VIEW_GRANULARITIES, Slot

TZ = ZoneInfo("America/New_York")


@pytest.mark.parametrize("minutes", [15, 30, 60, 75, 135])
def test_valid_durations(minutes: int) -> None:
    start = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
    slot = Slot(start_utc=start, end_utc=start + timedelta(minutes=minutes))
    assert slot.duration_minutes == minutes


@pytest.mark.parametrize("minutes", [0, 10, 20, -15])
def test_invalid_durations(minutes: int) -> None:
    start = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
    with pytest.raises(InvalidSlot):
        Slot(start_utc=start, end_utc=start + timedelta(minutes=minutes))


def test_unaligned_start_invalid() -> None:
    start = datetime(2026, 12, 3, 14, 7, tzinfo=timezone.utc)
    with pytest.raises(InvalidSlot):
        Slot(start_utc=start, end_utc=start + timedelta(minutes=60))


def test_naive_or_non_utc_invalid() -> None:
    naive = datetime(2026, 12, 3, 14, 0)
    with pytest.raises(InvalidSlot):
        Slot(start_utc=naive, end_utc=naive + timedelta(minutes=60))
    eastern = datetime(2026, 12, 3, 9, 0, tzinfo=TZ)
    with pytest.raises(InvalidSlot):
        Slot(start_utc=eastern, end_utc=eastern + timedelta(minutes=60))


def test_overlaps_touching_edges_do_not_conflict() -> None:
    a = Slot(
        start_utc=datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc),
        end_utc=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
    )
    b = Slot(
        start_utc=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
        end_utc=datetime(2026, 12, 3, 16, 0, tzinfo=timezone.utc),
    )
    assert not a.overlaps(b)
    assert a.overlaps(
        Slot(
            start_utc=datetime(2026, 12, 3, 14, 30, tzinfo=timezone.utc),
            end_utc=datetime(2026, 12, 3, 15, 30, tzinfo=timezone.utc),
        )
    )


def test_from_local_and_view_constants() -> None:
    slot = Slot.from_local(datetime(2026, 12, 3, 9, 0), 60, TZ)
    assert slot.duration_minutes == 60
    assert SLOT_STEP_MINUTES == 15
    assert VIEW_GRANULARITIES == (15, 30, 60)


def test_spring_forward_nonexistent_local_time() -> None:
    # 2027-03-14: 02:00 ET no existe.
    with pytest.raises(NonexistentLocalTime):
        to_utc(datetime(2027, 3, 14, 2, 30), TZ)


def test_fall_back_respects_fold() -> None:
    # 2027-11-07: 01:30 se repite.
    first = to_utc(datetime(2027, 11, 7, 1, 30, fold=0), TZ)
    second = to_utc(datetime(2027, 11, 7, 1, 30, fold=1), TZ)
    assert second - first == timedelta(hours=1)
    assert to_local(first, TZ).fold == 0
    assert to_local(second, TZ).fold == 1


def test_local_day_bounds_dst() -> None:
    spring_start, spring_end = local_day_bounds(date(2027, 3, 14), TZ)
    assert spring_end - spring_start == timedelta(hours=23)
    fall_start, fall_end = local_day_bounds(date(2027, 11, 7), TZ)
    assert fall_end - fall_start == timedelta(hours=25)


def test_operating_window() -> None:
    windows = (OperatingWindow(weekday=3, opens_at=time(6, 0), closes_at=time(18, 0)),)
    ok = Slot.from_local(datetime(2026, 12, 3, 9, 0), 60, TZ)  # Thursday
    ensure_within_windows(ok, windows, TZ)
    late = Slot.from_local(datetime(2026, 12, 3, 17, 30), 60, TZ)
    with pytest.raises(OutsideOperatingWindow):
        ensure_within_windows(late, windows, TZ)
