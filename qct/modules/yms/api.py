"""Puerta pública de YMS. En fase A solo reexporta tipos de dominio."""

from __future__ import annotations

from qct.modules.yms.domain.appointment import (
    LATE_TOLERANCE_MINUTES,
    NO_SHOW_AFTER_MINUTES,
    UNSET,
    Appointment,
    AppointmentReference,
    AppointmentSource,
    ReferenceType,
)
from qct.modules.yms.domain.conflicts import BookedSlot, ensure_dock_free, find_conflicts
from qct.modules.yms.domain.contact import EmailAddress, merge_recipients
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    DirectionNotEnabled,
    DockNotAvailable,
    InvalidEmail,
    InvalidSlot,
    InvalidTimeline,
    InvalidTransition,
    NonexistentLocalTime,
    NothingToRevert,
    OutsideOperatingWindow,
    ReasonRequired,
    VersionConflict,
    YmsError,
)
from qct.modules.yms.domain.history import (
    ActorKind,
    ScheduleChange,
    StateDuration,
    StatusChange,
    can_revert,
    revert_target,
    state_durations,
)
from qct.modules.yms.domain.operating_window import OperatingWindow, ensure_within_windows
from qct.modules.yms.domain.site import Site, SiteMode
from qct.modules.yms.domain.site_time import local_day_bounds, to_local, to_utc
from qct.modules.yms.domain.slot import SLOT_STEP_MINUTES, VIEW_GRANULARITIES, Slot
from qct.modules.yms.domain.status import (
    ACTIVE_STATUSES,
    REASON_REQUIRED_ACTIONS,
    TERMINAL_STATUSES,
    AppointmentAction,
    AppointmentStatus,
    allowed_actions,
    next_status,
)

__all__ = [
    "ACTIVE_STATUSES",
    "ActorKind",
    "Appointment",
    "AppointmentAction",
    "AppointmentNotFound",
    "AppointmentReference",
    "AppointmentSource",
    "AppointmentStatus",
    "BookedSlot",
    "Direction",
    "DirectionNotEnabled",
    "Dock",
    "DockDirection",
    "DockNotAvailable",
    "EmailAddress",
    "InvalidEmail",
    "InvalidSlot",
    "InvalidTimeline",
    "InvalidTransition",
    "LATE_TOLERANCE_MINUTES",
    "NO_SHOW_AFTER_MINUTES",
    "NonexistentLocalTime",
    "NothingToRevert",
    "OperatingWindow",
    "OutsideOperatingWindow",
    "REASON_REQUIRED_ACTIONS",
    "ReferenceType",
    "SLOT_STEP_MINUTES",
    "ScheduleChange",
    "Site",
    "SiteMode",
    "StateDuration",
    "StatusChange",
    "TERMINAL_STATUSES",
    "UNSET",
    "VIEW_GRANULARITIES",
    "VersionConflict",
    "YmsError",
    "ReasonRequired",
    "Slot",
    "allowed_actions",
    "can_revert",
    "ensure_dock_free",
    "ensure_within_windows",
    "find_conflicts",
    "local_day_bounds",
    "merge_recipients",
    "next_status",
    "revert_target",
    "state_durations",
    "to_local",
    "to_utc",
]
