"""Permisos por acción YMS y allowed_actions según features."""

from __future__ import annotations

from typing import Any, Sequence

from qct.modules.yms.domain.errors import YmsError
from qct.modules.yms.domain.history import StatusChange, can_revert
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus, allowed_actions

UPDATE_DRIVER_FEATURE = "update_driver"

ACTION_FEATURE: dict[AppointmentAction, str] = {
    AppointmentAction.CREATE: "create_request",
    AppointmentAction.CONFIRM: "approve",
    AppointmentAction.REJECT: "reject",
    AppointmentAction.MODIFY: "modify",
    AppointmentAction.RESCHEDULE: "reschedule",
    AppointmentAction.CANCEL: "cancel",
    AppointmentAction.MARK_NO_SHOW: "mark_no_show",
    AppointmentAction.CHECK_IN: "check_in",
    AppointmentAction.DOCK_IN: "dock_in",
    AppointmentAction.COMPLETE: "complete",
    AppointmentAction.REVERT: "revert_status",
}


def feature_for_action(action: AppointmentAction) -> str:
    feature = ACTION_FEATURE.get(action)
    if feature is None:
        raise YmsError(f"missing feature mapping for action {action.value}")
    return feature


def feature_allows_write(features: dict[str, Any] | None, feature_key: str) -> bool:
    """Misma regla que ``feature_allows(..., write=True)`` sin importar services."""
    if not features:
        return False
    if features.get("full_access"):
        return True
    for item in features.get("items") or []:
        if item.get("page_key") == "yms" and item.get("feature_key") == feature_key:
            return bool(item.get("can_write"))
    return False


def filter_allowed_actions(
    status: AppointmentStatus,
    history: Sequence[StatusChange],
    features: dict[str, Any] | None,
) -> tuple[str, ...]:
    """Acciones de avance + revert solo si la feature tiene can_write."""
    result: list[str] = []
    for action in sorted(allowed_actions(status), key=lambda item: item.value):
        feature = feature_for_action(action)
        if feature_allows_write(features, feature):
            result.append(action.value)

    if can_revert(status, history) and feature_allows_write(features, "revert_status"):
        result.append(AppointmentAction.REVERT.value)
    return tuple(result)
