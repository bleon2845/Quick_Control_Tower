"""Filtra allowed_actions según features del usuario (exige can_write)."""

from __future__ import annotations

from typing import Any, Sequence

from qct.modules.yms.domain.history import StatusChange, can_revert
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus, allowed_actions

ACTION_FEATURE: dict[AppointmentAction, str] = {
    AppointmentAction.CONFIRM: "approve_reject",
    AppointmentAction.REJECT: "approve_reject",
    AppointmentAction.MODIFY: "modify",
    AppointmentAction.RESCHEDULE: "reschedule",
    AppointmentAction.CANCEL: "cancel",
    AppointmentAction.MARK_NO_SHOW: "mark_no_show",
    AppointmentAction.CHECK_IN: "check_in",
    AppointmentAction.DOCK_IN: "dock_in",
    AppointmentAction.COMPLETE: "complete",
    AppointmentAction.REVERT: "revert_status",
}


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
        feature = ACTION_FEATURE.get(action)
        if feature is None:
            continue
        if feature_allows_write(features, feature):
            result.append(action.value)

    if can_revert(status, history) and feature_allows_write(features, "revert_status"):
        result.append(AppointmentAction.REVERT.value)
    return tuple(result)
