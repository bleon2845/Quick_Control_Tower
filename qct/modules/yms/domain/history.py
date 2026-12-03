"""Bitácoras de estado y de reprogramación; duraciones por tramo."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Sequence

from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus


class ActorKind(str, Enum):
    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"
    DEVICE = "device"


@dataclass(frozen=True, slots=True)
class StatusChange:
    from_status: AppointmentStatus | None
    to_status: AppointmentStatus
    action: AppointmentAction
    reason_code: str | None
    comment: str | None
    occurred_at: datetime
    actor_kind: ActorKind
    actor_ref: str | None
    is_revert: bool = False

    def __post_init__(self) -> None:
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware UTC")


@dataclass(frozen=True, slots=True)
class ScheduleChange:
    previous_start: datetime
    previous_end: datetime
    new_start: datetime
    new_end: datetime
    previous_suggested_dock_id: int | None
    reason_code: str
    comment: str | None
    occurred_at: datetime
    actor_kind: ActorKind
    actor_ref: str | None

    def __post_init__(self) -> None:
        for label, moment in (
            ("previous_start", self.previous_start),
            ("previous_end", self.previous_end),
            ("new_start", self.new_start),
            ("new_end", self.new_end),
            ("occurred_at", self.occurred_at),
        ):
            if moment.tzinfo is None:
                raise ValueError(f"{label} must be timezone-aware UTC")


@dataclass(frozen=True, slots=True)
class StateDuration:
    status: AppointmentStatus
    entered_at: datetime
    left_at: datetime | None
    minutes: int


def _is_status_changing(change: StatusChange) -> bool:
    """CREATE, avance, terminal o revert. modify/reschedule no cuentan."""
    if change.from_status is None:
        return True
    return change.from_status is not change.to_status


def revert_target(
    current: AppointmentStatus,
    changes: Sequence[StatusChange],
) -> StatusChange | None:
    """Último cambio real de estado que se puede deshacer, o None."""
    ordered = sorted(changes, key=lambda item: item.occurred_at)
    for change in reversed(ordered):
        if change.from_status is None:
            continue
        if change.from_status is change.to_status:
            continue
        if change.is_revert:
            return None
        if change.to_status is not current:
            return None
        return change
    return None


def can_revert(status: AppointmentStatus, changes: Sequence[StatusChange]) -> bool:
    return revert_target(status, changes) is not None


def state_durations(
    changes: Sequence[StatusChange],
    now: datetime,
) -> tuple[StateDuration, ...]:
    """Duración por tramo de estado. modify y reschedule no abren un tramo nuevo."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now_utc = now.astimezone(timezone.utc)
    if not changes:
        return ()

    ordered = sorted(changes, key=lambda item: item.occurred_at)
    segments = [change for change in ordered if _is_status_changing(change)]
    if not segments:
        return ()

    result: list[StateDuration] = []
    for index, change in enumerate(segments):
        entered = change.occurred_at.astimezone(timezone.utc)
        if index + 1 < len(segments):
            left = segments[index + 1].occurred_at.astimezone(timezone.utc)
        else:
            left = None
        end = left if left is not None else now_utc
        minutes = max(0, int((end - entered).total_seconds() // 60))
        result.append(
            StateDuration(
                status=change.to_status,
                entered_at=entered,
                left_at=left,
                minutes=minutes,
            )
        )
    return tuple(result)
