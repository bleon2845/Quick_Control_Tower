"""Impacto de cambios de configuración sobre citas activas."""

from __future__ import annotations

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.config_impact import (
    ActiveAppointmentImpact,
    appointments_on_dock,
    appointments_on_local_day,
    appointments_outside_weekly_hours,
)
from qct.modules.yms.domain.operating_window import OperatingWindow

TZ = ZoneInfo("America/New_York")


def _apt(
    number: str,
    start: datetime,
    end: datetime,
    *,
    dock_id: int | None = 1,
) -> ActiveAppointmentImpact:
    return ActiveAppointmentImpact(
        number=number,
        start_utc=start,
        end_utc=end,
        suggested_dock_id=dock_id,
    )


def test_appointments_outside_weekly_hours() -> None:
    windows = (
        OperatingWindow(3, time(8, 0), time(15, 0)),  # Thursday
    )
    # Thursday 2026-12-03 10:00–11:00 ET = 15:00–16:00 UTC
    ok = _apt(
        "APT-OK",
        datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 3, 16, 0, tzinfo=timezone.utc),
    )
    late = _apt(
        "APT-LATE",
        datetime(2026, 12, 3, 20, 0, tzinfo=timezone.utc),  # 15:00 ET
        datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc),
    )
    sunday = _apt(
        "APT-SUN",
        datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 6, 16, 0, tzinfo=timezone.utc),
    )
    affected = appointments_outside_weekly_hours((ok, late, sunday), windows, TZ)
    assert affected == ("APT-LATE", "APT-SUN")


def test_appointments_on_local_day_and_dock() -> None:
    day = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
    a = _apt("A", day, day.replace(hour=16), dock_id=1)
    b = _apt("B", day, day.replace(hour=16), dock_id=2)
    c = _apt(
        "C",
        datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc),
        dock_id=1,
    )
    assert appointments_on_local_day((a, b, c), day.astimezone(TZ).date(), TZ) == ("A", "B")
    assert appointments_on_dock((a, b, c), 1) == ("A", "C")
