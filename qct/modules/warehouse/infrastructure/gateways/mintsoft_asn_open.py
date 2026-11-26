"""Traduce ASN abiertos de Mintsoft al lenguaje del módulo.

La llamada HTTP ocurre aquí, fuera de la transacción.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Mapping, Sequence

from qct.core.errors import ConfigurationError
from qct.modules.warehouse.application.dto import OpenAsnFetch
from qct.modules.warehouse.domain.open_asn import (
    OpenAsnAllocation,
    OpenAsnAllocationSerial,
    OpenAsnError,
    OpenAsnLine,
    OpenAsnNameValue,
    is_open_status,
)

_ENDPOINT = "/api/ASN/List"
_ITEM_KEYS = ("Items", "items", "ASNItems", "asnItems")
_DEFAULT_PAGE_SIZE = 100
_DEFAULT_MAX_PAGES = 20


class MintsoftAsnOpenGateway:
    """Pide ASN por cliente, con ítems, y descarta los que ya no están abiertos."""

    def __init__(
        self,
        http: object | None = None,
        *,
        page_size: int = _DEFAULT_PAGE_SIZE,
        max_pages: int = _DEFAULT_MAX_PAGES,
        status_ids: Sequence[int] | None = None,
    ) -> None:
        self._http = http
        self._page_size = page_size if page_size > 0 else _DEFAULT_PAGE_SIZE
        self._max_pages = max_pages if max_pages > 0 else _DEFAULT_MAX_PAGES
        self._status_ids = tuple(status_ids) if status_ids is not None else _status_ids_from_env()

    def client_ids(self) -> list[int]:
        for name in ("ETL_ASN_OPEN_CLIENT_IDS", "ETL_ASN_CLIENT_IDS"):
            raw = os.environ.get(name, "").strip()
            if raw:
                return _parse_ids(raw, name)
        # legacy-adapter: mismos clientes activos que el resto de Mintsoft.
        from services.etl.sync_mintsoft_clients import get_active_client_ids_from_db

        return [int(client_id) for client_id in get_active_client_ids_from_db() or []]

    def fetch(self, client_id: int) -> OpenAsnFetch:
        if not self._status_ids:
            lines, complete = self._collect(client_id, None)
            return OpenAsnFetch(client_id, tuple(_unique(lines)), complete)
        merged: list[OpenAsnLine] = []
        complete = True
        for status_id in self._status_ids:
            lines, page_complete = self._collect(client_id, status_id)
            merged.extend(lines)
            complete = complete and page_complete
        return OpenAsnFetch(client_id, tuple(_unique(merged)), complete)

    def _collect(self, client_id: int, status_id: int | None) -> tuple[list[OpenAsnLine], bool]:
        lines: list[OpenAsnLine] = []
        previous_ids: tuple[object, ...] | None = None
        for page in range(1, self._max_pages + 1):
            params = _page_params(client_id, page, status_id)
            response = self._get(client_id, params)
            if not response:
                return lines, True
            page_ids = tuple(_asn_identity(row) for row in response)
            if previous_ids is not None and page_ids == previous_ids:
                # La página no avanzó: no sabemos si hay más ASN abiertos.
                return lines, False
            previous_ids = page_ids
            lines.extend(_lines_from_page(response, client_id))
            if len(response) < self._page_size:
                return lines, True
        return lines, False

    def _get(self, client_id: int, params: Mapping[str, object]) -> list[dict[str, object]]:
        try:
            response = self._client().get(_ENDPOINT, params=dict(params))
        except Exception as error:
            raise OpenAsnError(f"Mintsoft no respondió para el cliente {client_id}.") from error
        if not isinstance(response, list):
            raise OpenAsnError(f"Mintsoft devolvió una respuesta inesperada para el cliente {client_id}.")
        return [row for row in response if isinstance(row, dict)]

    def _client(self) -> object:
        if self._http is None:
            # legacy-adapter: mismo cliente HTTP y la misma credencial ms-apikey.
            from services.api.base_api import BaseApiService
            from services.config import require_mintsoft_config

            base_url, api_key = require_mintsoft_config()
            self._http = BaseApiService(base_url, api_key)
        return self._http


def _page_params(client_id: int, page: int, status_id: int | None) -> dict[str, object]:
    params: dict[str, object] = {
        "ClientId": client_id,
        "IncludeASNItems": True,
        "PageNo": page,
    }
    if status_id is not None:
        params["ASNStatusId"] = status_id
    return params


def _status_ids_from_env() -> tuple[int, ...]:
    raw = os.environ.get("ETL_ASN_OPEN_STATUS_IDS", "").strip()
    if not raw:
        return ()
    return tuple(_parse_ids(raw, "ETL_ASN_OPEN_STATUS_IDS"))


def _parse_ids(raw: str, name: str) -> list[int]:
    try:
        return [int(part.strip()) for part in raw.split(",") if part.strip()]
    except ValueError as error:
        raise ConfigurationError(f"{name} debe ser una lista de enteros.") from error


def _lines_from_page(rows: Sequence[Mapping[str, object]], client_id: int) -> list[OpenAsnLine]:
    lines: list[OpenAsnLine] = []
    for row in rows:
        status = _status_name(row)
        if not is_open_status(status):
            continue
        asn_id = _positive_int(row.get("ID") or row.get("Id"))
        if asn_id is None:
            continue
        items = _items(row)
        if not items:
            line = _line(client_id, asn_id, 0, status or "", row, None)
            if line is not None:
                lines.append(line)
            continue
        for item in items:
            item_id = _positive_int(item.get("ID") or item.get("Id"))
            if item_id is None:
                continue
            line = _line(client_id, asn_id, item_id, status or "", row, item)
            if line is not None:
                lines.append(line)
    return lines


def _line(
    client_id: int,
    asn_id: int,
    asn_item_id: int,
    status_name: str,
    header: Mapping[str, object],
    item: Mapping[str, object] | None,
) -> OpenAsnLine | None:
    payload = _payload(header, item)
    status = header.get("ASNStatus") if isinstance(header.get("ASNStatus"), dict) else {}
    if not status and isinstance(header.get("AsnStatus"), dict):
        status = header.get("AsnStatus")
    status_map = status if isinstance(status, dict) else {}
    return OpenAsnLine(
        client_id=client_id,
        asn_id=asn_id,
        asn_item_id=asn_item_id,
        status_name=status_name,
        po_reference=_text(header.get("POReference") or header.get("POREFERENCE")),
        sku=_text(_item_value(item, "SKU", "Sku")),
        quantity_expected=_decimal(_item_value(item, "QuantityExpected", "QUANTITYEXPECTED")),
        quantity_received=_decimal(
            _item_value(item, "QuantityReceieved", "QuantityReceived", "QUANTITYRECEIEVED")
        ),
        expected_delivery_at=_timestamp(
            header.get("EstimatedDelivery")
            or header.get("EstimatedDeliveryDate")
            or header.get("ESTIMATEDDELIVERY")
        ),
        payload=payload,
        client_short_name=_text(header.get("CLIENTSHORTNAME") or header.get("ClientShortName")),
        supplier=_text(header.get("Supplier")),
        product_supplier_id=_int(header.get("ProductSupplierId")),
        product_supplier=_text(header.get("ProductSupplier")),
        estimated_time_to_dock_at=_timestamp(header.get("EstimatedTimeToDock")),
        warehouse_booked_at=_timestamp(header.get("WarehouseBookedDate")),
        booked_in_at=_timestamp(header.get("BookedInDate")),
        comments=_text(header.get("Comments")),
        goods_in_type=_text(header.get("GoodsInType")),
        quantity=_decimal(header.get("Quantity")),
        status_id=_int(status_map.get("ID")),
        status_updated_at=_timestamp(status_map.get("LastUpdated")),
        status_updated_by=_text(status_map.get("LastUpdatedByUser")),
        warehouse_id=_int(header.get("WarehouseId")),
        mintsoft_client_id=_int(header.get("ClientId")),
        source_updated_at=_timestamp(header.get("LastUpdated")),
        source_updated_by=_text(header.get("LastUpdatedByUser")),
        product_id=_int(_item_value(item, "ProductId")),
        quantity_booked=_decimal(_item_value(item, "QuantityBooked")),
        on_order=_decimal(_item_value(item, "OnOrder")),
        sscc_number=_text(_item_value(item, "SSCCNumber")),
        ean=_text(_item_value(item, "EAN")),
        upc=_text(_item_value(item, "UPC")),
        product_name=_text(_item_value(item, "NAME", "Name")),
        has_serial_number=_bool(_item_value(item, "HasSerialNumber")),
        has_expiry_date=_bool(_item_value(item, "HasExpiryDate")),
        has_batch_number=_bool(_item_value(item, "HasBatchNumber")),
        product_image_url=_text(_item_value(item, "ProductImageURL")),
        name_values=_name_values(item),
        allocations=_allocations(item),
    )


def _payload(header: Mapping[str, object], item: Mapping[str, object] | None) -> dict[str, object]:
    body = {key: _jsonable(value) for key, value in header.items() if key not in _ITEM_KEYS}
    if item is not None:
        body["Item"] = _jsonable(dict(item))
    return body


def _items(row: Mapping[str, object]) -> list[Mapping[str, object]]:
    for key in _ITEM_KEYS:
        raw = row.get(key)
        if isinstance(raw, list):
            return [item for item in raw if isinstance(item, dict)]
        if isinstance(raw, dict):
            return [raw]
    return []


def _status_name(row: Mapping[str, object]) -> str | None:
    status = row.get("ASNStatus") or row.get("AsnStatus")
    if isinstance(status, dict):
        return _text(status.get("Name") or status.get("name"))
    return _text(status)


def _name_values(item: Mapping[str, object] | None) -> tuple[OpenAsnNameValue, ...]:
    entries = _dict_list(None if item is None else item.get("ASNItemNameValues"))
    return tuple(
        OpenAsnNameValue(
            name_value_id=_int(entry.get("ID")),
            name=_text(entry.get("Name")),
            value=_text(entry.get("Value")),
            source_updated_at=_timestamp(entry.get("LastUpdated")),
            source_updated_by=_text(entry.get("LastUpdatedByUser")),
        )
        for entry in entries
    )


def _allocations(item: Mapping[str, object] | None) -> tuple[OpenAsnAllocation, ...]:
    entries = _dict_list(None if item is None else item.get("ASNItemAllocations"))
    return tuple(_allocation(entry) for entry in entries)


def _allocation(entry: Mapping[str, object]) -> OpenAsnAllocation:
    pool = tuple(
        serial
        for raw in entry.get("SerialsForPool") or []
        if (serial := _text(raw)) is not None
    ) if isinstance(entry.get("SerialsForPool"), list) else ()
    serials = tuple(
        OpenAsnAllocationSerial(
            allocation_serial_id=_int(serial.get("ID")),
            serial_no=_text(serial.get("SerialNo")),
            is_unexpected=_bool(serial.get("IsUnexpected")),
            is_claimed_from_pool=_bool(serial.get("IsClaimedFromPool")),
            source_updated_at=_timestamp(serial.get("LastUpdated")),
            source_updated_by=_text(serial.get("LastUpdatedByUser")),
        )
        for serial in _dict_list(entry.get("ASNItemAllocationSerials"))
    )
    return OpenAsnAllocation(
        allocation_id=_int(entry.get("ID")),
        asn_item_id=_int(entry.get("ASNItemId")),
        quantity=_decimal(entry.get("Quantity")),
        location_id=_int(entry.get("LocationId")),
        expiry_at=_timestamp(entry.get("ExpiryDate")),
        batch_no=_text(entry.get("BatchNo")),
        serial_no=_text(entry.get("SerialNo")),
        complete=_bool(entry.get("Complete")),
        robot_putaway=_bool(entry.get("RobotPutaway")),
        storage_item_id=_int(entry.get("StorageItemId")),
        product_id=_int(entry.get("ProductId")),
        sku=_text(entry.get("SKU")),
        putaway_override_comment=_text(entry.get("PutawayOverrideComment")),
        source_updated_at=_timestamp(entry.get("LastUpdated")),
        source_updated_by=_text(entry.get("LastUpdatedByUser")),
        serials_for_pool=pool,
        serials=serials,
    )


def _dict_list(value: object) -> list[Mapping[str, object]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _item_value(item: Mapping[str, object] | None, *keys: str) -> object:
    if item is None:
        return None
    for key in keys:
        if item.get(key) not in (None, ""):
            return item.get(key)
    return None


def _asn_identity(row: Mapping[str, object]) -> object:
    return row.get("ID") or row.get("Id")


def _unique(lines: Sequence[OpenAsnLine]) -> list[OpenAsnLine]:
    found: dict[str, OpenAsnLine] = {}
    for line in lines:
        found[line.external_id] = line
    return list(found.values())


def _int(value: object) -> int | None:
    """Entero de origen, incluido el cero. Un booleano no es un identificador."""
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _bool(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().casefold()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return None


def _positive_int(value: object) -> int | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    return number


def _text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _decimal(value: object) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _timestamp(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def _jsonable(value: object) -> object:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    return str(value)
