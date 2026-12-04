"""Validación de horario semanal."""

from __future__ import annotations

from datetime import time

import pytest

from qct.modules.yms.domain.errors import InvalidConfig
from qct.modules.yms.domain.weekly_hours import WeekdayHoursDraft, validate_weekly_hours


def _week(*, working: set[int], opens: str = "08:00", closes: str = "15:00"):
    oh, om = map(int, opens.split(":"))
    ch, cm = map(int, closes.split(":"))
    return tuple(
        WeekdayHoursDraft(
            weekday=day,
            is_working=day in working,
            opens_at=time(oh, om) if day in working else None,
            closes_at=time(ch, cm) if day in working else None,
        )
        for day in range(7)
    )


def test_validate_weekly_hours_ok() -> None:
    windows = validate_weekly_hours(_week(working={0, 1, 2, 3, 4}))
    assert [window.weekday for window in windows] == [0, 1, 2, 3, 4]


def test_validate_weekly_hours_rejects_misaligned() -> None:
    drafts = list(_week(working={0}))
    drafts[0] = WeekdayHoursDraft(0, True, time(8, 7), time(15, 0))
    with pytest.raises(InvalidConfig, match="align"):
        validate_weekly_hours(tuple(drafts))


def test_validate_weekly_hours_rejects_open_after_close() -> None:
    drafts = list(_week(working={0}))
    drafts[0] = WeekdayHoursDraft(0, True, time(16, 0), time(8, 0))
    with pytest.raises(InvalidConfig, match="before"):
        validate_weekly_hours(tuple(drafts))
