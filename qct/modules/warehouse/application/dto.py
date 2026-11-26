"""Datos que cruzan los casos de uso de ASN abierto."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from qct.modules.warehouse.domain.open_asn import OpenAsnLine


@dataclass(frozen=True, slots=True)
class OpenAsnFetch:
    """Resultado de un cliente. `complete` indica que la última página vino corta."""

    client_id: int
    lines: tuple[OpenAsnLine, ...]
    complete: bool


@dataclass(frozen=True, slots=True)
class OpenAsnLineView:
    """Línea que el módulo expone. Sin el payload crudo."""

    client_id: int
    asn_id: int
    asn_item_id: int
    status_name: str
    po_reference: str | None
    sku: str | None
    quantity_expected: Decimal | None
    quantity_received: Decimal | None
    expected_delivery_at: datetime | None
    extracted_at: datetime


@dataclass(frozen=True, slots=True)
class ReceivingSourceLine:
    """Línea abierta, todavía sin la medición de Receiving."""

    client_id: int
    mintsoft_client_id: int | None
    client_short_name: str | None
    asn_id: int
    asn_item_id: int
    po_reference: str | None
    supplier: str | None
    product_supplier_id: int | None
    product_supplier: str | None
    expected_delivery_at: datetime | None
    estimated_time_to_dock_at: datetime | None
    warehouse_booked_at: datetime | None
    booked_in_at: datetime | None
    comments: str | None
    goods_in_type: str | None
    quantity: Decimal | None
    status_name: str
    status_id: int | None
    status_updated_at: datetime | None
    status_updated_by: str | None
    warehouse_id: int | None
    source_updated_at: datetime | None
    source_updated_by: str | None
    product_id: int | None
    sku: str | None
    product_name: str | None
    ean: str | None
    upc: str | None
    quantity_expected: Decimal | None
    quantity_received: Decimal | None
    quantity_booked: Decimal | None
    on_order: Decimal | None
    sscc_number: str | None
    has_serial_number: bool | None
    has_expiry_date: bool | None
    has_batch_number: bool | None
    product_image_url: str | None


@dataclass(frozen=True, slots=True)
class OpenAsnLoadResult:
    clients: int
    lines: int
    dropped_closed: int


@dataclass(frozen=True, slots=True)
class OpenAsnExtractResult:
    load: OpenAsnLoadResult
    failed_clients: tuple[int, ...]
