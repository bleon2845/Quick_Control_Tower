"""Regla de ASN abierto. No conoce Mintsoft ni la base."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

SOURCE = "mintsoft"

# Mismos cierres que el analítico de ASN, más cancelado y completo.
CLOSED_STATUS_KEYS = frozenset(
    {
        "BOOKEDIN",
        "BOOKEDINPARTIAL",
        "PARTIALLYBOOKED",
        "CANCELLED",
        "CANCELED",
        "COMPLETE",
        "COMPLETED",
    }
)


class OpenAsnError(Exception):
    """La extracción de ASN abiertos no pudo completarse."""


def compact_status(value: str) -> str:
    """Deja solo letras y números en mayúsculas."""
    return "".join(character for character in value.upper() if character.isalnum())


def is_open_status(value: str | None) -> bool:
    """Un ASN abierto tiene estado y no está reservado, cancelado ni completo."""
    if value is None or not value.strip():
        return False
    key = compact_status(value)
    return bool(key) and key not in CLOSED_STATUS_KEYS


@dataclass(frozen=True, slots=True)
class OpenAsnNameValue:
    """Valor adicional de la línea. Se conserva tal como llega."""

    name_value_id: int | None
    name: str | None
    value: str | None
    source_updated_at: datetime | None
    source_updated_by: str | None


@dataclass(frozen=True, slots=True)
class OpenAsnAllocationSerial:
    """Serie declarada en una asignación."""

    allocation_serial_id: int | None
    serial_no: str | None
    is_unexpected: bool | None
    is_claimed_from_pool: bool | None
    source_updated_at: datetime | None
    source_updated_by: str | None


@dataclass(frozen=True, slots=True)
class OpenAsnAllocation:
    """Asignación de ubicación de una línea."""

    allocation_id: int | None
    asn_item_id: int | None
    quantity: Decimal | None
    location_id: int | None
    expiry_at: datetime | None
    batch_no: str | None
    serial_no: str | None
    complete: bool | None
    robot_putaway: bool | None
    storage_item_id: int | None
    product_id: int | None
    sku: str | None
    putaway_override_comment: str | None
    source_updated_at: datetime | None
    source_updated_by: str | None
    serials_for_pool: tuple[str, ...]
    serials: tuple[OpenAsnAllocationSerial, ...]


@dataclass(frozen=True, slots=True)
class OpenAsnLine:
    """Una línea de ASN que sigue abierta, con el detalle completo de origen."""

    client_id: int
    asn_id: int
    asn_item_id: int
    status_name: str
    po_reference: str | None
    sku: str | None
    quantity_expected: Decimal | None
    quantity_received: Decimal | None
    expected_delivery_at: datetime | None
    payload: dict[str, object]
    client_short_name: str | None = None
    supplier: str | None = None
    product_supplier_id: int | None = None
    product_supplier: str | None = None
    estimated_time_to_dock_at: datetime | None = None
    warehouse_booked_at: datetime | None = None
    booked_in_at: datetime | None = None
    comments: str | None = None
    goods_in_type: str | None = None
    quantity: Decimal | None = None
    status_id: int | None = None
    status_updated_at: datetime | None = None
    status_updated_by: str | None = None
    warehouse_id: int | None = None
    mintsoft_client_id: int | None = None
    source_updated_at: datetime | None = None
    source_updated_by: str | None = None
    product_id: int | None = None
    quantity_booked: Decimal | None = None
    on_order: Decimal | None = None
    sscc_number: str | None = None
    ean: str | None = None
    upc: str | None = None
    product_name: str | None = None
    has_serial_number: bool | None = None
    has_expiry_date: bool | None = None
    has_batch_number: bool | None = None
    product_image_url: str | None = None
    name_values: tuple[OpenAsnNameValue, ...] = ()
    allocations: tuple[OpenAsnAllocation, ...] = ()

    @property
    def external_id(self) -> str:
        return f"{self.client_id}:{self.asn_id}:{self.asn_item_id}"
