"""Validaciones compartidas de slot (solicitud y reprogramación)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.application.dto import SiteRow
from qct.modules.yms.application.ports import CatalogReadModel
from qct.modules.yms.domain.duration import validate_appointment_duration
from qct.modules.yms.domain.errors import InvalidSlot
from qct.modules.yms.domain.operating_window import OperatingWindow, ensure_within_windows
from qct.modules.yms.domain.site_closure import SiteClosure, ensure_site_open
from qct.modules.yms.domain.site_time import to_local
from qct.modules.yms.domain.slot import Slot


def build_validated_slot(
    *,
    catalog: CatalogReadModel,
    site: SiteRow,
    start_at: datetime,
    duration_minutes: int,
    now: datetime,
) -> Slot:
    """Duración del sitio, no en el pasado, sitio abierto y dentro de horario."""
    validate_appointment_duration(
        duration_minutes,
        min_appointment_minutes=site.min_appointment_minutes,
        duration_step_minutes=site.duration_step_minutes,
    )
    if start_at.tzinfo is None:
        raise InvalidSlot("start_at must include a timezone")
    start = start_at.astimezone(timezone.utc)
    slot = Slot(
        start_utc=start,
        end_utc=start + timedelta(minutes=duration_minutes),
    )
    if slot.start_utc < now.astimezone(timezone.utc):
        raise InvalidSlot("start_at must not be in the past")

    tz = ZoneInfo(site.timezone)
    local_day = to_local(slot.start_utc, tz).date()
    closures = tuple(
        SiteClosure(closed_on=row.closed_on, reason=row.reason)
        for row in catalog.closures(site.id, local_day, local_day)
    )
    ensure_site_open(local_day, closures)
    windows = tuple(
        OperatingWindow(row.weekday, row.opens_at, row.closes_at)
        for row in catalog.operating_windows(site.id)
    )
    ensure_within_windows(slot, windows, tz)
    return slot
