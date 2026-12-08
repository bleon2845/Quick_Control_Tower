"""Tipos de vehículo aceptados al crear/editar citas (lista cerrada)."""

from __future__ import annotations

from typing import Literal, get_args

VehicleTypeCode = Literal[
    "dry_van_53",
    "reefer",
    "container_20",
    "container_40",
    "flatbed",
    "sprinter_van",
]

VEHICLE_TYPE_CODES: tuple[str, ...] = get_args(VehicleTypeCode)


def is_vehicle_type_code(value: str | None) -> bool:
    if value is None:
        return True
    return value in VEHICLE_TYPE_CODES
