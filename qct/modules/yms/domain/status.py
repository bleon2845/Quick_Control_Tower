"""Estados, acciones y transiciones de una cita YMS."""

from __future__ import annotations

from enum import Enum

from qct.modules.yms.domain.errors import InvalidTransition


class AppointmentStatus(str, Enum):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    ARRIVED = "arrived"
    AT_DOCK = "at_dock"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class AppointmentAction(str, Enum):
    CREATE = "create"
    CONFIRM = "confirm"
    REJECT = "reject"
    MODIFY = "modify"
    RESCHEDULE = "reschedule"
    CANCEL = "cancel"
    MARK_NO_SHOW = "mark_no_show"
    CHECK_IN = "check_in"
    DOCK_IN = "dock_in"
    COMPLETE = "complete"
    REVERT = "revert"


ACTIVE_STATUSES: frozenset[AppointmentStatus] = frozenset(
    {
        AppointmentStatus.REQUESTED,
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.ARRIVED,
        AppointmentStatus.AT_DOCK,
    }
)

TERMINAL_STATUSES: frozenset[AppointmentStatus] = frozenset(
    {
        AppointmentStatus.COMPLETED,
        AppointmentStatus.REJECTED,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    }
)

REASON_REQUIRED_ACTIONS: frozenset[AppointmentAction] = frozenset(
    {
        AppointmentAction.REJECT,
        AppointmentAction.RESCHEDULE,
        AppointmentAction.CANCEL,
        AppointmentAction.MARK_NO_SHOW,
        AppointmentAction.REVERT,
    }
)

# Avance y acciones sobre el mismo estado. CREATE y REVERT no entran aquí.
_TRANSITIONS: dict[AppointmentStatus, dict[AppointmentAction, AppointmentStatus]] = {
    AppointmentStatus.REQUESTED: {
        AppointmentAction.CONFIRM: AppointmentStatus.CONFIRMED,
        AppointmentAction.REJECT: AppointmentStatus.REJECTED,
        AppointmentAction.MODIFY: AppointmentStatus.REQUESTED,
        AppointmentAction.RESCHEDULE: AppointmentStatus.REQUESTED,
        AppointmentAction.CANCEL: AppointmentStatus.CANCELLED,
    },
    AppointmentStatus.CONFIRMED: {
        AppointmentAction.MODIFY: AppointmentStatus.CONFIRMED,
        AppointmentAction.RESCHEDULE: AppointmentStatus.CONFIRMED,
        AppointmentAction.CANCEL: AppointmentStatus.CANCELLED,
        AppointmentAction.MARK_NO_SHOW: AppointmentStatus.NO_SHOW,
        AppointmentAction.CHECK_IN: AppointmentStatus.ARRIVED,
    },
    AppointmentStatus.ARRIVED: {
        AppointmentAction.DOCK_IN: AppointmentStatus.AT_DOCK,
    },
    AppointmentStatus.AT_DOCK: {
        AppointmentAction.COMPLETE: AppointmentStatus.COMPLETED,
    },
}


def next_status(current: AppointmentStatus, action: AppointmentAction) -> AppointmentStatus:
    """Devuelve el estado destino o lanza InvalidTransition."""
    if action is AppointmentAction.REVERT or action is AppointmentAction.CREATE:
        raise InvalidTransition(f"{action.value} is not part of the forward transition table")
    options = _TRANSITIONS.get(current)
    if options is None or action not in options:
        raise InvalidTransition(f"{action.value} is not allowed from {current.value}")
    return options[action]


def allowed_actions(status: AppointmentStatus) -> frozenset[AppointmentAction]:
    """Acciones de avance desde el estado. Revert va aparte vía can_revert."""
    return frozenset(_TRANSITIONS.get(status, {}).keys())
