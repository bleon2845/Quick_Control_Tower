"""Conversión entre hora local del sitio y UTC, con horario de verano."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.errors import NonexistentLocalTime


def to_utc(local_naive: datetime, tz: ZoneInfo) -> datetime:
    """Convierte una hora local ingenua a UTC.

    Lanza NonexistentLocalTime en el hueco de marzo.
    Respeta ``fold`` en la hora repetida de noviembre.
    """
    if local_naive.tzinfo is not None:
        raise ValueError("local datetime must be naive")
    aware = local_naive.replace(tzinfo=tz)
    utc = aware.astimezone(timezone.utc)
    roundtrip = utc.astimezone(tz)
    if (
        roundtrip.year,
        roundtrip.month,
        roundtrip.day,
        roundtrip.hour,
        roundtrip.minute,
        roundtrip.second,
        roundtrip.microsecond,
    ) != (
        local_naive.year,
        local_naive.month,
        local_naive.day,
        local_naive.hour,
        local_naive.minute,
        local_naive.second,
        local_naive.microsecond,
    ):
        raise NonexistentLocalTime(
            f"{local_naive.isoformat()} does not exist in {tz.key}"
        )
    return utc


def to_local(moment: datetime, tz: ZoneInfo) -> datetime:
    """Devuelve el instante en la zona del sitio (aware)."""
    if moment.tzinfo is None:
        raise ValueError("moment must be timezone-aware")
    return moment.astimezone(tz)


def local_day_bounds(day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """Inicio y fin UTC del día local. En DST el día dura 23 h o 25 h."""
    start_local = datetime(day.year, day.month, day.day, 0, 0, 0)
    next_day = day + timedelta(days=1)
    end_local = datetime(next_day.year, next_day.month, next_day.day, 0, 0, 0)
    return to_utc(start_local, tz), to_utc(end_local, tz)
