"""Tests for Primus Sales Rep resolution from contactInformation."""

from services.etl.primus_sales_rep import resolve_sales_rep_name, sales_rep_name_from_contact


def test_sales_rep_from_contact_array() -> None:
    contact = {
        "salesRep": [{"id": 1, "name": "Mauricio Castro"}],
        "controlUser": {"id": 2, "name": "Other"},
    }
    assert sales_rep_name_from_contact(contact) == "Mauricio Castro"


def test_resolve_prefers_sales_rep_over_user_name() -> None:
    row = {
        "userName": "santiago.dossman",
        "contactInformation": {
            "salesRep": [{"id": 1280732642, "name": "Mauricio Castro"}],
        },
    }
    assert resolve_sales_rep_name(row) == "Mauricio Castro"


def test_resolve_fallback_user_name_when_sales_rep_empty() -> None:
    row = {
        "userName": "yesnery.herrera",
        "contactInformation": {"salesRep": []},
    }
    assert resolve_sales_rep_name(row) == "Yesnery Herrera"


def test_normalize_collapses_spaces_and_logins() -> None:
    from services.etl.primus_sales_rep import normalize_sales_rep_display_name

    assert normalize_sales_rep_display_name("Santiago  Dossman") == "Santiago Dossman"
    assert normalize_sales_rep_display_name("santiago.dossman") == "Santiago Dossman"
    assert normalize_sales_rep_display_name("sara.escobar.sanchez") == "Sara Escobar Sanchez"


def test_resolve_from_nested_payload() -> None:
    row = {
        "user_name": "login.user",
        "payload": {
            "contactInformation": {
                "salesRep": [{"id": 9, "name": "Claudia Duran"}],
            },
        },
    }
    assert resolve_sales_rep_name(row) == "Claudia Duran"


def test_booking_partition_uses_sales_rep() -> None:
    from services.etl.primus_open_closed import booking_to_partition_params

    params = booking_to_partition_params(
        {
            "BOLId": 99,
            "BOLNumber": "BL99",
            "shipmentMode": "LTL",
            "userName": "login.user",
            "contactInformation": {
                "salesRep": [{"id": 1, "name": "Juan Rojas"}],
            },
            "thirdParty": {"name": "Acme"},
            "trackingInformation": {
                "bookDate": "2025-12-18 10:00:00",
                "lastStatusInternal": "ETA TO SHIPPER",
            },
            "accountingInformation": {"customerQuoteAmount": 100},
        }
    )
    assert params is not None
    assert params["user_name"] == "Juan Rojas"
