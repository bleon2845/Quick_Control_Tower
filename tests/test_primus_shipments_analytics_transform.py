"""Tests de transform primus_shipments_analytics."""

from services.etl.primus_shipments_analytics_transform import (
    ETAPA_EN_TRANSITO,
    ETAPA_PENDIENTE_BOOKING,
    _row_to_analytics_params,
    compute_etapa,
    compute_shipment_status,
    normalize_linea,
    resolve_bill_to_amount,
    resolve_cost_amount,
)


def test_compute_shipment_status_in_transit() -> None:
    assert (
        compute_shipment_status(
            last_status_internal="SHIPMENT IS IN TRANSIT",
            vendor_name="Any Vendor",
            shipment_mode="LTL",
        )
        == "In Transit"
    )


def test_compute_shipment_status_pending_family_box_truck() -> None:
    assert (
        compute_shipment_status(
            last_status_internal="ETA TO SHIPPER",
            vendor_name="FAMILY BOX TRUCK",
            shipment_mode="FTL",
        )
        == "Pending to Pick Up"
    )


def test_compute_shipment_status_pending_non_ftl() -> None:
    assert (
        compute_shipment_status(
            last_status_internal="ETA TO SHIPPER",
            vendor_name="Other Carrier",
            shipment_mode="LTL",
        )
        == "Pending to Pick Up"
    )


def test_compute_shipment_status_eta_ftl_no_match() -> None:
    assert (
        compute_shipment_status(
            last_status_internal="ETA TO SHIPPER",
            vendor_name="Other Carrier",
            shipment_mode="FTL",
        )
        is None
    )


def test_compute_etapa_pending_and_transit() -> None:
    assert compute_etapa("SHIPMENT CREATED") == ETAPA_PENDIENTE_BOOKING
    assert compute_etapa("PICKUP DISPATCHED") == ETAPA_EN_TRANSITO


def test_normalize_linea() -> None:
    assert normalize_linea("LTL") == "LTL"
    assert normalize_linea("FULL TRUCKLOAD") == "FTL"
    assert normalize_linea("OTHER") == "OTRO"


def test_resolve_bill_and_cost() -> None:
    assert resolve_bill_to_amount(invoice_amount=100.0, customer_quote_amount=80.0) == 100.0
    assert resolve_bill_to_amount(invoice_amount=0.0, customer_quote_amount=80.0) == 80.0
    assert resolve_cost_amount(vendor_cost=50.0, cost_quote_amount=40.0) == (50.0, "Booking Real")
    assert resolve_cost_amount(vendor_cost=None, cost_quote_amount=40.0) == (40.0, "Estimado")


def test_row_to_analytics_params_extracts_payload_fields() -> None:
    params = _row_to_analytics_params(
        {
            "bol_id": 123,
            "bol_number": "BL123",
            "bol_document_url": "https://example.com/doc",
            "shipment_mode": "LTL",
            "total_weight": 100.0,
            "total_pieces": 2,
            "uom": "US",
            "shipper_name": "Shipper",
            "shipper_city": "Miami",
            "shipper_state": "FL",
            "consignee_name": "Consignee",
            "consignee_city": "Dallas",
            "consignee_state": "TX",
            "vendor_name": "FAMILY BOX TRUCK",
            "vendor_cost": 250.0,
            "user_name": "user1",
            "created_from": "Primus",
            "category": "LTL",
            "book_date_from": "2026-07-19",
            "book_date_to": "2026-07-21",
            "payload": {
                "thirdParty": {"name": "Logy Global LLC"},
                "pickupInformation": {
                    "type": "PO",
                    "timeFrom": "09:00:00",
                    "timeTo": "16:00:00",
                    "appointmentDate": "",
                },
                "deliveryInformation": {
                    "timeFrom": "09:00:00",
                    "timeTo": "16:00:00",
                    "appointmentDate": "",
                },
                "trackingInformation": {
                    "bookDate": "2026-07-13 14:14:40",
                    "dispatchDate": "2026-07-13 14:18:00",
                    "pickupDateActual": "2026-07-13 18:19:25",
                    "deliveryDateActual": "2026-07-16 09:39:00",
                    "lastStatusExternal": "INVOICED",
                    "lastStatusInternal": "ETA TO SHIPPER",
                    "pickupDateEstimated": "2026-07-13",
                    "deliveryDateEstimated": "2026-07-15",
                },
                "accountingInformation": {
                    "GPActual": 14.284,
                    "invoiced": True,
                    "GPEstimated": 14.284,
                    "costQuoteId": 1682615790,
                    "invoicePaid": False,
                    "invoiceAmount": 333.24,
                    "costQuoteAmount": 285.64,
                    "costQuoteNumber": 461240122,
                    "customerQuoteId": 419752177,
                    "profitUSDActual": 47.6,
                    "profitUSDEstimated": 47.6,
                    "customerQuoteAmount": 333.24,
                    "customerQuoteNumber": 57343,
                },
            },
        }
    )
    assert params is not None
    assert params["status"] == "Pending to Pick Up"
    assert params["etapa"] == ETAPA_EN_TRANSITO
    assert params["linea"] == "LTL"
    assert params["third_party_name"] == "Logy Global LLC"
    assert params["lane"] == "FL - TX"
    assert params["bill_to_amount"] == 333.24
    assert params["cost_amount"] == 250.0
    assert params["cost_source"] == "Booking Real"
    assert params["pickup_type"] == "PO"
    assert params["pickup_time_from"] == "09:00:00"
    assert params["cost_quote_id"] == 1682615790
    assert params["customer_quote_number"] == "57343"
    assert params["track_last_status_internal"] == "ETA TO SHIPPER"
