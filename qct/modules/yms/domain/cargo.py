"""Tipo de recibo y material de la solicitud."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from qct.modules.yms.domain.errors import InvalidConfig


class ReceivingType(str, Enum):
    NORMAL = "normal"
    RETURN = "return"


class MaterialType(str, Enum):
    PALLETS = "pallets"
    CARTONS = "cartons"


@dataclass(frozen=True, slots=True)
class CargoSpec:
    receiving_type: ReceivingType
    material_type: MaterialType | None
    expected_pallets: int | None
    expected_cartons: int | None


def normalize_cargo(
    receiving_type: ReceivingType,
    *,
    material_type: MaterialType | None,
    quantity: int | None,
) -> CargoSpec:
    if receiving_type is ReceivingType.RETURN:
        return CargoSpec(
            receiving_type=ReceivingType.RETURN,
            material_type=None,
            expected_pallets=None,
            expected_cartons=None,
        )
    if material_type is None:
        raise InvalidConfig("material_type is required for normal receiving")
    if quantity is None or quantity <= 0:
        raise InvalidConfig("material quantity must be an integer > 0")
    if material_type is MaterialType.PALLETS:
        return CargoSpec(
            receiving_type=ReceivingType.NORMAL,
            material_type=MaterialType.PALLETS,
            expected_pallets=quantity,
            expected_cartons=None,
        )
    return CargoSpec(
        receiving_type=ReceivingType.NORMAL,
        material_type=MaterialType.CARTONS,
        expected_pallets=None,
        expected_cartons=quantity,
    )
