"""Escritura de la extracción abierta. El SQL vive solo aquí."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Sequence

from sqlalchemy import text

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.warehouse.application.dto import OpenAsnFetch
from qct.modules.warehouse.domain.open_asn import SOURCE, OpenAsnAllocation, OpenAsnLine

_CHUNK = 250

_DELETE_POOL = text(
    """
    DELETE FROM staging.asn_open_allocation_pool
    WHERE client_id = :client_id
    """
)

_DELETE_SERIAL = text(
    """
    DELETE FROM staging.asn_open_allocation_serial
    WHERE client_id = :client_id
    """
)

_DELETE_ALLOCATION = text(
    """
    DELETE FROM staging.asn_open_item_allocation
    WHERE client_id = :client_id
    """
)

_DELETE_NAME = text(
    """
    DELETE FROM staging.asn_open_item_name_value
    WHERE client_id = :client_id
    """
)

_DELETE_LINE_POOL = text(
    """
    DELETE FROM staging.asn_open_allocation_pool
    WHERE client_id = :client_id
      AND asn_id = :asn_id
      AND asn_item_id = :asn_item_id
    """
)

_DELETE_LINE_SERIAL = text(
    """
    DELETE FROM staging.asn_open_allocation_serial
    WHERE client_id = :client_id
      AND asn_id = :asn_id
      AND asn_item_id = :asn_item_id
    """
)

_DELETE_LINE_ALLOCATION = text(
    """
    DELETE FROM staging.asn_open_item_allocation
    WHERE client_id = :client_id
      AND asn_id = :asn_id
      AND asn_item_id = :asn_item_id
    """
)

_DELETE_LINE_NAME = text(
    """
    DELETE FROM staging.asn_open_item_name_value
    WHERE client_id = :client_id
      AND asn_id = :asn_id
      AND asn_item_id = :asn_item_id
    """
)

_DELETE_CLIENT_CHILDREN = (
    _DELETE_POOL,
    _DELETE_SERIAL,
    _DELETE_ALLOCATION,
    _DELETE_NAME,
)

_DELETE_LINE_CHILDREN = (
    _DELETE_LINE_POOL,
    _DELETE_LINE_SERIAL,
    _DELETE_LINE_ALLOCATION,
    _DELETE_LINE_NAME,
)

_LINE_COLUMNS = (
    "client_id",
    "asn_id",
    "asn_item_id",
    "status_name",
    "po_reference",
    "sku",
    "quantity_expected",
    "quantity_received",
    "expected_delivery_at",
    "extracted_at",
    "client_short_name",
    "supplier",
    "product_supplier_id",
    "product_supplier",
    "estimated_time_to_dock_at",
    "warehouse_booked_at",
    "booked_in_at",
    "comments",
    "goods_in_type",
    "quantity",
    "status_id",
    "status_updated_at",
    "status_updated_by",
    "warehouse_id",
    "mintsoft_client_id",
    "source_updated_at",
    "source_updated_by",
    "product_id",
    "quantity_booked",
    "on_order",
    "sscc_number",
    "ean",
    "upc",
    "product_name",
    "has_serial_number",
    "has_expiry_date",
    "has_batch_number",
    "product_image_url",
)

_INSERT_STAGING = text(
    "INSERT INTO staging.asn_open_line ("
    + ", ".join(_LINE_COLUMNS)
    + ") VALUES ("
    + ", ".join(f":{name}" for name in _LINE_COLUMNS)
    + ")"
)

_UPSERT_STAGING = text(
    "INSERT INTO staging.asn_open_line ("
    + ", ".join(_LINE_COLUMNS)
    + ") VALUES ("
    + ", ".join(f":{name}" for name in _LINE_COLUMNS)
    + ") ON CONFLICT (client_id, asn_id, asn_item_id) DO UPDATE SET "
    + ", ".join(
        f"{name} = EXCLUDED.{name}"
        for name in _LINE_COLUMNS
        if name not in {"client_id", "asn_id", "asn_item_id"}
    )
    + ", updated_at = now()"
)

_INSERT_NAME = text(
    """
    INSERT INTO staging.asn_open_item_name_value (
        client_id, asn_id, asn_item_id, ordinal, name_value_id, name, value,
        source_updated_at, source_updated_by
    ) VALUES (
        :client_id, :asn_id, :asn_item_id, :ordinal, :name_value_id, :name, :value,
        :source_updated_at, :source_updated_by
    )
    """
)

_INSERT_ALLOCATION = text(
    """
    INSERT INTO staging.asn_open_item_allocation (
        client_id, asn_id, asn_item_id, ordinal, allocation_id, allocation_asn_item_id,
        quantity, location_id, expiry_at, batch_no, serial_no, complete, robot_putaway,
        storage_item_id, product_id, sku, putaway_override_comment,
        source_updated_at, source_updated_by
    ) VALUES (
        :client_id, :asn_id, :asn_item_id, :ordinal, :allocation_id, :allocation_asn_item_id,
        :quantity, :location_id, :expiry_at, :batch_no, :serial_no, :complete, :robot_putaway,
        :storage_item_id, :product_id, :sku, :putaway_override_comment,
        :source_updated_at, :source_updated_by
    )
    """
)

_INSERT_SERIAL = text(
    """
    INSERT INTO staging.asn_open_allocation_serial (
        client_id, asn_id, asn_item_id, allocation_ordinal, ordinal,
        allocation_serial_id, serial_no, is_unexpected, is_claimed_from_pool,
        source_updated_at, source_updated_by
    ) VALUES (
        :client_id, :asn_id, :asn_item_id, :allocation_ordinal, :ordinal,
        :allocation_serial_id, :serial_no, :is_unexpected, :is_claimed_from_pool,
        :source_updated_at, :source_updated_by
    )
    """
)

_INSERT_POOL = text(
    """
    INSERT INTO staging.asn_open_allocation_pool (
        client_id, asn_id, asn_item_id, allocation_ordinal, ordinal, serial_no
    ) VALUES (
        :client_id, :asn_id, :asn_item_id, :allocation_ordinal, :ordinal, :serial_no
    )
    """
)

_DELETE_STAGING = text(
    """
    DELETE FROM staging.asn_open_line
    WHERE client_id = :client_id
    """
)

_DELETE_RAW = text(
    """
    DELETE FROM raw.asn_open_extract
    WHERE source = :source
      AND client_id = :client_id
    """
)

_INSERT_RAW = text(
    """
    INSERT INTO raw.asn_open_extract (
        source, external_id, client_id, asn_id, asn_item_id, payload, ingested_at
    ) VALUES (
        :source, :external_id, :client_id, :asn_id, :asn_item_id,
        CAST(:payload AS jsonb), :ingested_at
    )
    """
)

_UPSERT_RAW = text(
    """
    INSERT INTO raw.asn_open_extract (
        source, external_id, client_id, asn_id, asn_item_id, payload, ingested_at
    ) VALUES (
        :source, :external_id, :client_id, :asn_id, :asn_item_id,
        CAST(:payload AS jsonb), :ingested_at
    )
    ON CONFLICT (source, external_id) DO UPDATE SET
        payload = EXCLUDED.payload,
        ingested_at = EXCLUDED.ingested_at
    """
)


class SqlOpenAsnRepository:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def save(self, fetches: Sequence[OpenAsnFetch], extracted_at: datetime) -> int:
        stored = 0
        for fetch in fetches:
            if fetch.complete:
                self._delete_client(fetch.client_id)
                stored += self._write(fetch.lines, extracted_at, upsert=False)
            else:
                stored += self._write(fetch.lines, extracted_at, upsert=True)
        return stored

    def _delete_client(self, client_id: int) -> None:
        connection = self._uow.connection
        for statement in _DELETE_CLIENT_CHILDREN:
            connection.execute(statement, {"client_id": client_id})
        connection.execute(_DELETE_STAGING, {"client_id": client_id})
        connection.execute(_DELETE_RAW, {"source": SOURCE, "client_id": client_id})

    def _write(self, lines: Sequence[OpenAsnLine], extracted_at: datetime, *, upsert: bool) -> int:
        if not lines:
            return 0
        if upsert:
            for line in lines:
                self._delete_line_children(line)
        staging_sql = _UPSERT_STAGING if upsert else _INSERT_STAGING
        raw_sql = _UPSERT_RAW if upsert else _INSERT_RAW
        connection = self._uow.connection
        staging_rows = [_staging_row(line, extracted_at) for line in lines]
        raw_rows = [_raw_row(line, extracted_at) for line in lines]
        for start in range(0, len(lines), _CHUNK):
            connection.execute(staging_sql, staging_rows[start : start + _CHUNK])
            connection.execute(raw_sql, raw_rows[start : start + _CHUNK])
        self._insert_children(lines)
        return len(lines)

    def _delete_line_children(self, line: OpenAsnLine) -> None:
        params = {
            "client_id": line.client_id,
            "asn_id": line.asn_id,
            "asn_item_id": line.asn_item_id,
        }
        connection = self._uow.connection
        for statement in _DELETE_LINE_CHILDREN:
            connection.execute(statement, params)

    def _insert_children(self, lines: Sequence[OpenAsnLine]) -> None:
        connection = self._uow.connection
        names: list[dict[str, object]] = []
        allocations: list[dict[str, object]] = []
        serials: list[dict[str, object]] = []
        pool: list[dict[str, object]] = []
        for line in lines:
            names.extend(_name_rows(line))
            for ordinal, allocation in enumerate(line.allocations, start=1):
                allocations.append(_allocation_row(line, ordinal, allocation))
                serials.extend(_serial_rows(line, ordinal, allocation))
                pool.extend(_pool_rows(line, ordinal, allocation))
        _execute_chunks(connection, _INSERT_NAME, names)
        _execute_chunks(connection, _INSERT_ALLOCATION, allocations)
        _execute_chunks(connection, _INSERT_SERIAL, serials)
        _execute_chunks(connection, _INSERT_POOL, pool)


def _execute_chunks(connection: object, statement: object, rows: Sequence[dict[str, object]]) -> None:
    if not rows:
        return
    for start in range(0, len(rows), _CHUNK):
        connection.execute(statement, rows[start : start + _CHUNK])  # type: ignore[attr-defined]


def _staging_row(line: OpenAsnLine, extracted_at: datetime) -> dict[str, object]:
    values = {
        "client_id": line.client_id,
        "asn_id": line.asn_id,
        "asn_item_id": line.asn_item_id,
        "status_name": line.status_name,
        "po_reference": line.po_reference,
        "sku": line.sku,
        "quantity_expected": line.quantity_expected,
        "quantity_received": line.quantity_received,
        "expected_delivery_at": line.expected_delivery_at,
        "extracted_at": extracted_at,
        "client_short_name": line.client_short_name,
        "supplier": line.supplier,
        "product_supplier_id": line.product_supplier_id,
        "product_supplier": line.product_supplier,
        "estimated_time_to_dock_at": line.estimated_time_to_dock_at,
        "warehouse_booked_at": line.warehouse_booked_at,
        "booked_in_at": line.booked_in_at,
        "comments": line.comments,
        "goods_in_type": line.goods_in_type,
        "quantity": line.quantity,
        "status_id": line.status_id,
        "status_updated_at": line.status_updated_at,
        "status_updated_by": line.status_updated_by,
        "warehouse_id": line.warehouse_id,
        "mintsoft_client_id": line.mintsoft_client_id,
        "source_updated_at": line.source_updated_at,
        "source_updated_by": line.source_updated_by,
        "product_id": line.product_id,
        "quantity_booked": line.quantity_booked,
        "on_order": line.on_order,
        "sscc_number": line.sscc_number,
        "ean": line.ean,
        "upc": line.upc,
        "product_name": line.product_name,
        "has_serial_number": line.has_serial_number,
        "has_expiry_date": line.has_expiry_date,
        "has_batch_number": line.has_batch_number,
        "product_image_url": line.product_image_url,
    }
    missing = [name for name in _LINE_COLUMNS if name not in values]
    if missing:
        raise KeyError(", ".join(missing))
    return values


def _name_rows(line: OpenAsnLine) -> list[dict[str, object]]:
    return [
        {
            "client_id": line.client_id,
            "asn_id": line.asn_id,
            "asn_item_id": line.asn_item_id,
            "ordinal": ordinal,
            "name_value_id": entry.name_value_id,
            "name": entry.name,
            "value": entry.value,
            "source_updated_at": entry.source_updated_at,
            "source_updated_by": entry.source_updated_by,
        }
        for ordinal, entry in enumerate(line.name_values, start=1)
    ]


def _allocation_row(line: OpenAsnLine, ordinal: int, allocation: OpenAsnAllocation) -> dict[str, object]:
    return {
        "client_id": line.client_id,
        "asn_id": line.asn_id,
        "asn_item_id": line.asn_item_id,
        "ordinal": ordinal,
        "allocation_id": allocation.allocation_id,
        "allocation_asn_item_id": allocation.asn_item_id,
        "quantity": allocation.quantity,
        "location_id": allocation.location_id,
        "expiry_at": allocation.expiry_at,
        "batch_no": allocation.batch_no,
        "serial_no": allocation.serial_no,
        "complete": allocation.complete,
        "robot_putaway": allocation.robot_putaway,
        "storage_item_id": allocation.storage_item_id,
        "product_id": allocation.product_id,
        "sku": allocation.sku,
        "putaway_override_comment": allocation.putaway_override_comment,
        "source_updated_at": allocation.source_updated_at,
        "source_updated_by": allocation.source_updated_by,
    }


def _serial_rows(line: OpenAsnLine, allocation_ordinal: int, allocation: OpenAsnAllocation) -> list[dict[str, object]]:
    return [
        {
            "client_id": line.client_id,
            "asn_id": line.asn_id,
            "asn_item_id": line.asn_item_id,
            "allocation_ordinal": allocation_ordinal,
            "ordinal": ordinal,
            "allocation_serial_id": serial.allocation_serial_id,
            "serial_no": serial.serial_no,
            "is_unexpected": serial.is_unexpected,
            "is_claimed_from_pool": serial.is_claimed_from_pool,
            "source_updated_at": serial.source_updated_at,
            "source_updated_by": serial.source_updated_by,
        }
        for ordinal, serial in enumerate(allocation.serials, start=1)
    ]


def _pool_rows(line: OpenAsnLine, allocation_ordinal: int, allocation: OpenAsnAllocation) -> list[dict[str, object]]:
    return [
        {
            "client_id": line.client_id,
            "asn_id": line.asn_id,
            "asn_item_id": line.asn_item_id,
            "allocation_ordinal": allocation_ordinal,
            "ordinal": ordinal,
            "serial_no": serial_no,
        }
        for ordinal, serial_no in enumerate(allocation.serials_for_pool, start=1)
    ]


def _raw_row(line: OpenAsnLine, extracted_at: datetime) -> dict[str, object]:
    return {
        "source": SOURCE,
        "external_id": line.external_id,
        "client_id": line.client_id,
        "asn_id": line.asn_id,
        "asn_item_id": line.asn_item_id,
        "payload": json.dumps(line.payload, default=str),
        "ingested_at": extracted_at,
    }
