"""Duración de cita: mínimo y paso configurables por sitio (múltiplos de 15)."""

from __future__ import annotations

from qct.modules.yms.domain.errors import InvalidConfig, InvalidSlot
from qct.modules.yms.domain.slot import SLOT_STEP_MINUTES


def validate_site_duration_config(
    min_appointment_minutes: int,
    duration_step_minutes: int,
) -> None:
    for label, value in (
        ("min_appointment_minutes", min_appointment_minutes),
        ("duration_step_minutes", duration_step_minutes),
    ):
        if value < SLOT_STEP_MINUTES or value % SLOT_STEP_MINUTES != 0:
            raise InvalidConfig(
                f"{label} must be a multiple of {SLOT_STEP_MINUTES} and >= {SLOT_STEP_MINUTES}"
            )


def validate_appointment_duration(
    duration_minutes: int,
    *,
    min_appointment_minutes: int,
    duration_step_minutes: int,
) -> None:
    """Duración >= mínimo y (duración - mínimo) múltiplo del paso."""
    validate_site_duration_config(min_appointment_minutes, duration_step_minutes)
    if duration_minutes < min_appointment_minutes:
        raise InvalidSlot(
            f"duration must be at least {min_appointment_minutes} minutes"
        )
    rem = duration_minutes - min_appointment_minutes
    if rem % duration_step_minutes != 0:
        raise InvalidSlot(
            f"duration must be {min_appointment_minutes} + n×{duration_step_minutes} minutes"
        )
    if duration_minutes % SLOT_STEP_MINUTES != 0:
        raise InvalidSlot(
            f"duration must be a multiple of {SLOT_STEP_MINUTES} minutes"
        )


def duration_options(
    *,
    min_appointment_minutes: int,
    duration_step_minutes: int,
    max_minutes: int,
) -> tuple[int, ...]:
    """Duraciones válidas hasta max_minutes inclusive."""
    validate_site_duration_config(min_appointment_minutes, duration_step_minutes)
    if max_minutes < min_appointment_minutes:
        return ()
    values: list[int] = []
    current = min_appointment_minutes
    while current <= max_minutes:
        values.append(current)
        current += duration_step_minutes
    return tuple(values)
