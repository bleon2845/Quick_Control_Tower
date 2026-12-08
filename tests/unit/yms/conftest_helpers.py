"""Helpers compartidos para pruebas YMS (no es conftest de pytest)."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from qct.modules.yms.domain.appointment import Appointment, AppointmentReference, ReferenceType
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection, DockKind
from qct.modules.yms.domain.history import ActorKind, StatusChange
from qct.modules.yms.domain.slot import Slot

TZ = ZoneInfo("America/New_York")
ACTOR = ActorKind.USER
AT0 = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)


def make_slot(
    start: datetime | None = None,
    *,
    minutes: int = 60,
) -> Slot:
    begin = start or AT0
    from datetime import timedelta

    return Slot(start_utc=begin, end_utc=begin + timedelta(minutes=minutes))


def make_dock(
    *,
    dock_id: int = 1,
    direction: DockDirection = DockDirection.INBOUND,
    kind: DockKind = DockKind.DOCK,
) -> Dock:
    return Dock(
        id=dock_id,
        site_id=1,
        code=f"D-{dock_id:02d}" if kind is DockKind.DOCK else f"RAMP-{dock_id:02d}",
        name=f"Dock {dock_id}" if kind is DockKind.DOCK else "Ramp (oversized)",
        direction=direction,
        is_active=True,
        kind=kind,
    )


def make_request(
    *,
    number: str = "APT-26-00001",
    slot: Slot | None = None,
    at: datetime = AT0,
    client_id: int = 10,
    suggested_dock_id: int = 1,
) -> tuple[Appointment, StatusChange]:
    return Appointment.request(
        number=number,
        site_id=1,
        client_id=client_id,
        slot=slot or make_slot(),
        references=(AppointmentReference(ReferenceType.ASN, "26000038"),),
        notify_emails=("ops@example.com",),
        direction=Direction.INBOUND,
        suggested_dock_id=suggested_dock_id,
        at=at,
        actor_kind=ACTOR,
        actor_ref="user:1",
    )


def make_confirmed(
    *,
    number: str = "APT-26-00002",
    slot: Slot | None = None,
    suggested_dock_id: int = 1,
    at: datetime = AT0,
) -> tuple[Appointment, StatusChange]:
    requested, _ = make_request(number=number, slot=slot, at=at)
    return requested.confirm(
        suggested_dock_id=suggested_dock_id,
        at=at,
        actor_kind=ACTOR,
        actor_ref="user:1",
    )
