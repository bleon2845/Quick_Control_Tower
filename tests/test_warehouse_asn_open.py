"""ASN abiertos: estado, paginación y carga sin mezclarlos con los cerrados."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from qct.modules.warehouse.application.commands.load_open_asn import LoadOpenAsn, LoadOpenAsnHandler
from qct.modules.warehouse.application.dto import OpenAsnFetch
from qct.modules.warehouse.domain.open_asn import OpenAsnError, OpenAsnLine, is_open_status
from qct.modules.warehouse.infrastructure.gateways.mintsoft_asn_open import MintsoftAsnOpenGateway
from qct.modules.warehouse.interface.jobs import run_open_asn_extract

_ROOT = Path(__file__).resolve().parents[1]


def test_open_status_keeps_new_and_rejects_booked_in() -> None:
    assert is_open_status("NEW")
    assert is_open_status("Awaiting Delivery")
    assert not is_open_status("BOOKEDIN")
    assert not is_open_status("Booked In - Partial")
    assert not is_open_status("PARTIALLYBOOKED")
    assert not is_open_status("CANCELLED")
    assert not is_open_status("Complete")
    assert not is_open_status(None)
    assert not is_open_status("   ")


def test_gateway_pages_by_client_with_items_and_stops_on_a_short_page() -> None:
    http = _Http(
        {
            1: [_asn(1, "NEW"), _asn(2, "BOOKEDIN")],
            2: [_asn(3, "Awaiting Delivery", items=[{"ID": 9, "SKU": "ABC", "QuantityExpected": "4"}])],
            3: [_asn(4, "NEW")],
        }
    )
    gateway = MintsoftAsnOpenGateway(http, page_size=2, max_pages=5)
    fetch = gateway.fetch(7)

    assert fetch.complete is True
    assert [line.asn_id for line in fetch.lines] == [1, 3]
    assert fetch.lines[1].asn_item_id == 9
    assert fetch.lines[1].sku == "ABC"
    assert fetch.lines[1].quantity_expected == Decimal("4")
    assert len(http.calls) == 2
    for endpoint, params in http.calls:
        assert endpoint == "/api/ASN/List"
        assert params["ClientId"] == 7
        assert params["IncludeASNItems"] is True
        assert "PageNo" in params
        assert not any("book" in key.casefold() for key in params)


def test_gateway_stops_when_the_page_repeats() -> None:
    http = _Http({1: [_asn(1, "NEW"), _asn(2, "NEW")], 2: [_asn(1, "NEW"), _asn(2, "NEW")]})
    gateway = MintsoftAsnOpenGateway(http, page_size=2, max_pages=5)
    fetch = gateway.fetch(7)
    assert fetch.complete is False
    assert len(http.calls) == 2
    assert [line.asn_id for line in fetch.lines] == [1, 2]


def test_gateway_marks_a_full_last_page_as_incomplete() -> None:
    http = _Http({1: [_asn(1, "NEW"), _asn(2, "NEW")]})
    gateway = MintsoftAsnOpenGateway(http, page_size=2, max_pages=1)
    fetch = gateway.fetch(11)
    assert fetch.complete is False
    assert [line.asn_id for line in fetch.lines] == [1, 2]


def test_load_drops_closed_lines_and_opens_the_transaction_after_extract() -> None:
    order: list[str] = []
    source = _Source(
        {
            7: OpenAsnFetch(7, (_line(7, 1, "NEW"), _line(7, 2, "BOOKEDIN")), True),
        },
        order,
    )
    repository = _Repository(order)
    result = run_open_asn_extract(source, LoadOpenAsnHandler(_UnitOfWork(order), repository))

    assert order == ["fetch", "tx", "save"]
    saved = repository.fetches[0]
    assert saved.complete is True
    assert [line.asn_id for line in saved.lines] == [1]
    assert result.load.clients == 1
    assert result.load.lines == 1
    assert result.load.dropped_closed == 1
    assert result.failed_clients == ()


def test_a_failed_client_is_not_replaced() -> None:
    order: list[str] = []
    source = _Source({7: OpenAsnError("Mintsoft no respondió para el cliente 7.")}, order)
    repository = _Repository(order)
    with pytest.raises(OpenAsnError):
        run_open_asn_extract(source, LoadOpenAsnHandler(_UnitOfWork(order), repository))
    assert repository.fetches == []
    assert "tx" not in order


def test_extract_script_uses_the_warehouse_schemas() -> None:
    script = (_ROOT / "scripts" / "113_warehouse_asn_open.sql").read_text(encoding="utf-8")
    assert "CREATE SCHEMA IF NOT EXISTS raw;" in script
    assert "CREATE SCHEMA IF NOT EXISTS staging;" in script
    assert "CREATE SCHEMA IF NOT EXISTS warehouse;" in script
    assert "CREATE TABLE IF NOT EXISTS raw.asn_open_extract" in script
    assert "CREATE TABLE IF NOT EXISTS staging.asn_open_line" in script
    assert "CREATE OR REPLACE VIEW warehouse.asn_open" in script
    assert "UNIQUE (source, external_id)" in script
    assert "CREATE TABLE IF NOT EXISTS public." not in script
    assert "INSERT INTO" not in script
    assert "ALTER TABLE public" not in script
    assert "DROP VIEW IF EXISTS warehouse.asn_open;" in script


class _Http:
    def __init__(self, pages: dict[int, list[dict[str, object]]]) -> None:
        self._pages = pages
        self.calls: list[tuple[str, dict[str, object]]] = []

    def get(self, endpoint: str, params: dict[str, object]) -> list[dict[str, object]]:
        self.calls.append((endpoint, dict(params)))
        page = int(params["PageNo"])  # type: ignore[arg-type]
        return self._pages.get(page, [])


class _UnitOfWork:
    def __init__(self, order: list[str]) -> None:
        self._order = order

    def __enter__(self) -> _UnitOfWork:
        self._order.append("tx")
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    def publish(self, event: object) -> None:
        raise AssertionError(event)


class _Repository:
    def __init__(self, order: list[str]) -> None:
        self._order = order
        self.fetches: list[OpenAsnFetch] = []

    def save(self, fetches: tuple[OpenAsnFetch, ...], extracted_at: datetime) -> int:
        self._order.append("save")
        assert extracted_at.tzinfo is not None
        self.fetches.extend(fetches)
        return sum(len(fetch.lines) for fetch in fetches)


class _Source:
    def __init__(self, results: dict[int, OpenAsnFetch | OpenAsnError], order: list[str]) -> None:
        self._results = results
        self._order = order

    def client_ids(self) -> list[int]:
        return list(self._results)

    def fetch(self, client_id: int) -> OpenAsnFetch:
        self._order.append("fetch")
        result = self._results[client_id]
        if isinstance(result, OpenAsnError):
            raise result
        return result


def _asn(
    asn_id: int,
    status: str,
    items: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {
        "ID": asn_id,
        "ASNStatus": {"Name": status},
        "POReference": "PO-1",
        "EstimatedDeliveryDate": "2026-11-24T15:00:00Z",
    }
    if items is not None:
        row["Items"] = items
    return row


def _line(client_id: int, asn_id: int, status: str) -> OpenAsnLine:
    return OpenAsnLine(
        client_id=client_id,
        asn_id=asn_id,
        asn_item_id=1,
        status_name=status,
        po_reference=None,
        sku=None,
        quantity_expected=None,
        quantity_received=None,
        expected_delivery_at=datetime(2026, 11, 24, tzinfo=timezone.utc),
        payload={},
    )


def test_gateway_keeps_the_full_asn_and_item_detail() -> None:
    item = {
        "ID": 9,
        "ASNId": 3,
        "ProductId": 50,
        "QuantityExpected": 4,
        "QuantityReceieved": 1,
        "QuantityBooked": 2,
        "OnOrder": 3,
        "SSCCNumber": "SSCC",
        "Complete": False,
        "Comments": "línea",
        "SourceLineId": "L-1",
        "SKU": "ABC",
        "EAN": "EAN",
        "UPC": "UPC",
        "NAME": "Perfil",
        "HasSerialNumber": True,
        "HasExpiryDate": False,
        "HasBatchNumber": True,
        "ProductImageURL": "https://example.test/a.png",
        "LastUpdated": "2026-11-24T12:00:00Z",
        "LastUpdatedByUser": "ana",
        "ASNItemNameValues": [
            {"ID": 8, "Name": "Color", "Value": "Rojo", "LastUpdatedByUser": "ana"},
        ],
        "ASNItemAllocations": [
            {
                "ID": 15,
                "ASNItemId": 9,
                "Quantity": 2,
                "LocationId": 4,
                "ExpiryDate": "2026-12-01T00:00:00Z",
                "BatchNo": "B1",
                "SerialNo": "S1",
                "Complete": False,
                "RobotPutaway": True,
                "StorageItemId": 70,
                "ProductId": 50,
                "SKU": "ABC",
                "PutawayOverrideComment": "manual",
                "SerialsForPool": ["P1", "P2"],
                "ASNItemAllocationSerials": [
                    {
                        "ID": 21,
                        "ASNItemAllocationId": 15,
                        "SerialNo": "SER-1",
                        "IsUnexpected": False,
                        "IsClaimedFromPool": True,
                        "LastUpdatedByUser": "ana",
                    }
                ],
            }
        ],
    }
    header = {
        "ID": 3,
        "CLIENTSHORTNAME": "TRUSTSEAL",
        "POReference": "PO-1",
        "Supplier": "Proveedor",
        "ProductSupplierId": 6,
        "ProductSupplier": "Marca",
        "EstimatedDelivery": "2026-11-25T02:15:49Z",
        "EstimatedTimeToDock": "2026-11-25T03:00:00Z",
        "WarehouseBookedDate": "2026-11-26T00:00:00Z",
        "BookedInDate": None,
        "Comments": "cabecera",
        "GoodsInType": "Pallet",
        "Quantity": 6,
        "ASNStatus": {
            "Name": "AWAITINGDELIVERY",
            "Colour": "#fff",
            "TextColour": "#000",
            "ID": 3,
            "LastUpdatedByUser": "luke",
        },
        "ASNStatusId": 3,
        "Shipped": False,
        "HoursLogged": 1.5,
        "WarehouseId": 3,
        "ClientId": 11,
        "LastUpdatedByUser": "elianadiaz",
        "Items": [item],
    }
    line = MintsoftAsnOpenGateway(_Http({1: [header]}), page_size=50, max_pages=1).fetch(11).lines[0]

    assert line.client_short_name == "TRUSTSEAL"
    assert line.supplier == "Proveedor"
    assert line.product_supplier_id == 6
    assert line.goods_in_type == "Pallet"
    assert line.quantity == Decimal("6")
    assert line.status_id == 3
    assert line.warehouse_id == 3
    assert line.expected_delivery_at == datetime(2026, 11, 25, 2, 15, 49, tzinfo=timezone.utc)
    assert line.product_name == "Perfil"
    assert line.ean == "EAN"
    assert line.quantity_booked == Decimal("2")
    assert line.on_order == Decimal("3")
    assert line.has_serial_number is True
    assert line.name_values[0].name == "Color"
    assert line.name_values[0].value == "Rojo"
    assert line.allocations[0].location_id == 4
    assert line.allocations[0].serials_for_pool == ("P1", "P2")
    assert line.allocations[0].serials[0].serial_no == "SER-1"
    assert line.allocations[0].serials[0].is_claimed_from_pool is True
    item_payload = line.payload["Item"]
    assert isinstance(item_payload, dict)
    assert item_payload["ASNItemAllocations"][0]["SerialsForPool"] == ["P1", "P2"]


def test_empty_command_does_not_open_a_transaction() -> None:
    order: list[str] = []
    result = LoadOpenAsnHandler(_UnitOfWork(order), _Repository(order))(
        LoadOpenAsn(fetches=(), extracted_at=datetime.now(timezone.utc))
    )
    assert result.lines == 0
    assert order == []
