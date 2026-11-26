"""Lectura de ASN abiertos desde la vista del módulo."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import text

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.warehouse.application.dto import OpenAsnLineView, ReceivingSourceLine
from qct.modules.warehouse.domain.open_asn import OpenAsnError

_LIST = text(
    """
    SELECT
        client_id,
        asn_id,
        asn_item_id,
        status_name,
        po_reference,
        sku,
        quantity_expected,
        quantity_received,
        expected_delivery_at,
        extracted_at
    FROM warehouse.asn_open
    WHERE (:client_id IS NULL OR client_id = :client_id)
    ORDER BY client_id, asn_id, asn_item_id
    LIMIT :limit
    """
)


_RECEIVING = text(
    """
    SELECT
        client_id,
        mintsoft_client_id,
        client_short_name,
        asn_id,
        asn_item_id,
        po_reference,
        supplier,
        product_supplier_id,
        product_supplier,
        expected_delivery_at,
        estimated_time_to_dock_at,
        warehouse_booked_at,
        booked_in_at,
        comments,
        goods_in_type,
        quantity,
        status_name,
        status_id,
        status_updated_at,
        status_updated_by,
        warehouse_id,
        source_updated_at,
        source_updated_by,
        product_id,
        sku,
        product_name,
        ean,
        upc,
        quantity_expected,
        quantity_received,
        quantity_booked,
        on_order,
        sscc_number,
        has_serial_number,
        has_expiry_date,
        has_batch_number,
        product_image_url
    FROM warehouse.asn_open
    WHERE (:client_id IS NULL OR client_id = :client_id)
    ORDER BY client_id, asn_id, asn_item_id
    LIMIT :limit
    """
)


class SqlOpenAsnReadModel:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def list_lines(self, client_id: int | None, limit: int) -> tuple[OpenAsnLineView, ...]:
        result = self._uow.connection.execute(
            _LIST,
            {"client_id": client_id, "limit": limit},
        )
        return tuple(_view(row) for row in result)

    def list_receiving_lines(self, client_id: int | None, limit: int) -> tuple[ReceivingSourceLine, ...]:
        result = self._uow.connection.execute(
            _RECEIVING,
            {"client_id": client_id, "limit": limit},
        )
        return tuple(_receiving(row) for row in result)


def _view(row: object) -> OpenAsnLineView:
    mapping = row._mapping  # type: ignore[attr-defined]
    return OpenAsnLineView(
        client_id=int(mapping["client_id"]),
        asn_id=int(mapping["asn_id"]),
        asn_item_id=int(mapping["asn_item_id"]),
        status_name=str(mapping["status_name"]),
        po_reference=_text(mapping["po_reference"]),
        sku=_text(mapping["sku"]),
        quantity_expected=_decimal(mapping["quantity_expected"]),
        quantity_received=_decimal(mapping["quantity_received"]),
        expected_delivery_at=_timestamp(mapping["expected_delivery_at"]),
        extracted_at=_required_timestamp(mapping["extracted_at"]),
    )


def _receiving(row: object) -> ReceivingSourceLine:
    mapping = row._mapping  # type: ignore[attr-defined]
    return ReceivingSourceLine(
        client_id=int(mapping["client_id"]),
        mintsoft_client_id=_int(mapping["mintsoft_client_id"]),
        client_short_name=_text(mapping["client_short_name"]),
        asn_id=int(mapping["asn_id"]),
        asn_item_id=int(mapping["asn_item_id"]),
        po_reference=_text(mapping["po_reference"]),
        supplier=_text(mapping["supplier"]),
        product_supplier_id=_int(mapping["product_supplier_id"]),
        product_supplier=_text(mapping["product_supplier"]),
        expected_delivery_at=_timestamp(mapping["expected_delivery_at"]),
        estimated_time_to_dock_at=_timestamp(mapping["estimated_time_to_dock_at"]),
        warehouse_booked_at=_timestamp(mapping["warehouse_booked_at"]),
        booked_in_at=_timestamp(mapping["booked_in_at"]),
        comments=_text(mapping["comments"]),
        goods_in_type=_text(mapping["goods_in_type"]),
        quantity=_decimal(mapping["quantity"]),
        status_name=str(mapping["status_name"]),
        status_id=_int(mapping["status_id"]),
        status_updated_at=_timestamp(mapping["status_updated_at"]),
        status_updated_by=_text(mapping["status_updated_by"]),
        warehouse_id=_int(mapping["warehouse_id"]),
        source_updated_at=_timestamp(mapping["source_updated_at"]),
        source_updated_by=_text(mapping["source_updated_by"]),
        product_id=_int(mapping["product_id"]),
        sku=_text(mapping["sku"]),
        product_name=_text(mapping["product_name"]),
        ean=_text(mapping["ean"]),
        upc=_text(mapping["upc"]),
        quantity_expected=_decimal(mapping["quantity_expected"]),
        quantity_received=_decimal(mapping["quantity_received"]),
        quantity_booked=_decimal(mapping["quantity_booked"]),
        on_order=_decimal(mapping["on_order"]),
        sscc_number=_text(mapping["sscc_number"]),
        has_serial_number=_bool(mapping["has_serial_number"]),
        has_expiry_date=_bool(mapping["has_expiry_date"]),
        has_batch_number=_bool(mapping["has_batch_number"]),
        product_image_url=_text(mapping["product_image_url"]),
    )


def _int(value: object) -> int | None:
    if value is None:
        return None
    return int(value)


def _bool(value: object) -> bool | None:
    if value is None:
        return None
    return bool(value)


def _text(value: object) -> str | None:
    if value is None:
        return None
    text_value = str(value).strip()
    return text_value or None


def _decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _timestamp(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value
    return None


def _required_timestamp(value: object) -> datetime:
    parsed = _timestamp(value)
    if parsed is None:
        raise OpenAsnError("La línea abierta no tiene fecha de extracción.")
    return parsed
