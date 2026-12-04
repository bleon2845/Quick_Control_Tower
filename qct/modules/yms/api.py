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
from qct.modules.yms.domain.available_slots import AvailableStart, available_starts
from qct.modules.yms.domain.board_kpis import BoardKpis, board_kpis
from qct.modules.yms.domain.conflicts import BookedSlot, ensure_dock_free, find_conflicts
from qct.modules.yms.domain.contact import EmailAddress, merge_recipients
from qct.modules.yms.domain.dock import Direction, Dock, DockDirection
from qct.modules.yms.domain.dock_live import DockLiveState, DockLiveStatus, dock_live_status
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    ClientRequired,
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
    SiteNotFound,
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
    "AvailableStart",
    "BookedSlot",
    "BoardKpis",
    "ClientRequired",
    "Direction",
    "DirectionNotEnabled",
    "Dock",
    "DockDirection",
    "DockLiveState",
    "DockLiveStatus",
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
    "SiteNotFound",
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
    "available_starts",
    "board_kpis",
    "can_revert",
    "dock_live_status",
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
