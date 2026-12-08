"""Carga una cita y aplica las reglas comunes de escritura del personal."""

from __future__ import annotations

from qct.modules.yms.application.actions import feature_allows_write
from qct.modules.yms.application.ports import AppointmentRepository
from qct.modules.yms.application.scope import ClientScope, YmsForbidden, require_company
from qct.modules.yms.domain.appointment import Appointment
from qct.modules.yms.domain.errors import AppointmentNotFound, VersionConflict
from qct.modules.yms.domain.history import StatusChange


def load_for_staff_write(
    repository: AppointmentRepository,
    *,
    number: str,
    scope: ClientScope,
    features: dict,
    feature_key: str,
    expected_version: int,
    forbidden_client: str,
    forbidden_feature: str,
    action_label: str,
) -> tuple[Appointment, tuple[StatusChange, ...]]:
    appointment, history = repository.get(number, for_update=True)
    if scope.is_client:
        if scope.client_id != appointment.client_id:
            raise AppointmentNotFound(f"appointment {number} not found")
        raise YmsForbidden(forbidden_client)
    require_company(scope, action=action_label)
    if not feature_allows_write(features, feature_key):
        raise YmsForbidden(forbidden_feature)
    if expected_version != appointment.version:
        raise VersionConflict(
            f"appointment {appointment.number} version conflict "
            f"(expected {expected_version})"
        )
    return appointment, history
