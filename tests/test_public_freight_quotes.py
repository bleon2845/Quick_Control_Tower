from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from services.public_freight_quotes import (
    PublicQuoteInput,
    PublicQuoteValidationError,
    format_quote_number,
    freight_quote_list_filters,
    freight_quote_month_summary,
    normalize_public_quote,
)

UTC = timezone.utc
EASTERN = timezone(timedelta(hours=-5))


def _quote(**overrides: object) -> PublicQuoteInput:
    payload: dict[str, object] = {
        "issued_at": datetime(2026, 10, 1, 16, 7, tzinfo=UTC),
        "client_company_name": "Acme Logistics",
        "client_email": "Ops@Acme.com",
        "preparer_email": "Laura.Aguirre@quick.us",
        "client_phone": "305-555-0100",
        "customer_not_in_catalog": True,
        "assigned_bdm": "Juan Rojas",
        "origin_state": "fl",
        "origin_city": "Miami",
        "origin_zip": "33101",
        "destination_state": "TX",
        "destination_city": "Dallas",
        "destination_zip": "75201",
        "origin_country": None,
        "origin_location_name": None,
        "origin_address": None,
        "destination_country": None,
        "destination_location_name": None,
        "destination_address": None,
        "drayage_port_side": None,
        "service_type": "FTL",
        "equipment_type": "Reefer",
        "commodity": "Reefer",
        "weight_lb": Decimal("42000"),
        "length_in": None,
        "width_in": None,
        "height_in": None,
        "packaging_type": "Pallet",
        "packaging_quantity": 12,
        "special_requirements": "  Keep at 34 F  ",
        "rate_type": None,
        "cost_amount": Decimal("1500"),
        "sale_amount": Decimal("1890.50"),
        "quote_status": "Quoted",
    }
    payload.update(overrides)
    if payload.get("service_type") == "Drayage" and "price_confirmed" not in overrides:
        payload["price_confirmed"] = True
    return PublicQuoteInput(**payload)  # type: ignore[arg-type]


def test_validity_is_72_hours_after_issue_time() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    quote = normalize_public_quote(_quote(issued_at=issued), now=issued)
    assert quote.valid_until == issued + timedelta(hours=72)
    assert quote.client_email == "ops@acme.com"
    assert quote.preparer_email == "laura.aguirre@quick.us"
    assert quote.origin_state == "FL"
    assert quote.special_requirements == "Keep at 34 F"
    assert quote.cost_amount == Decimal("1500.00")
    assert quote.sale_amount == Decimal("1890.50")
    assert quote.rate_type is None


def test_quote_number_uses_the_customer_local_date() -> None:
    issued = datetime(2026, 10, 1, 23, 30, tzinfo=EASTERN)
    assert format_quote_number(7, issued) == "QCT-20261001-00007"


def test_equipment_does_not_require_dimensions() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    for equipment in ("Flatbed", "Step Deck", "Dry Van 53'"):
        quote = normalize_public_quote(_quote(equipment_type=equipment), now=issued)
        assert quote.length_in is None


def test_drayage_accepts_any_combination_of_flags() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    quote = normalize_public_quote(
        _quote(
            service_type="Drayage",
            equipment_type="Container 40'",
            commodity="Reefer, Bonded, Reefer",
            origin_state="AK",
            origin_city="Anchorage",
            origin_zip="99501",
            origin_country="UNITED STATES",
            origin_location_name="Port of Anchorage",
            origin_address="2000 Anchorage Port Road",
            destination_state="AK",
            destination_city="Whittier",
            destination_zip="99693",
            destination_country="United States",
            destination_location_name=None,
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        ),
        now=issued,
    )
    assert quote.commodity == "Bonded, Reefer"
    general = normalize_public_quote(
        _quote(
            service_type="Drayage",
            equipment_type="Container 40'",
            commodity="Reefer, General Cargo",
            origin_state="AK",
            origin_city="Anchorage",
            origin_zip="99501",
            origin_country="UNITED STATES",
            origin_location_name="Port of Anchorage",
            origin_address="2000 Anchorage Port Road",
            destination_state="AK",
            destination_city="Whittier",
            destination_zip="99693",
            destination_country="United States",
            destination_location_name=None,
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        ),
        now=issued,
    )
    assert general.commodity == "General Cargo, Reefer"
    assert quote.destination_country == "UNITED STATES"
    assert quote.destination_location_name is None
    blank = normalize_public_quote(
        _quote(
            service_type="Drayage",
            equipment_type="OGG",
            commodity=None,
            origin_state="AK",
            origin_city="Anchorage",
            origin_zip="99501",
            origin_country="UNITED STATES",
            origin_location_name="Port of Anchorage",
            origin_address="2000 Anchorage Port Road",
            destination_state="AK",
            destination_city="Whittier",
            destination_zip="99693",
            destination_country="UNITED STATES",
            destination_location_name=None,
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        ),
        now=issued,
    )
    assert blank.commodity is None
    pending = normalize_public_quote(
        _quote(
            service_type="Drayage",
            equipment_type="Container 40'",
            commodity=None,
            price_confirmed=False,
            sale_amount=None,
            cost_amount=None,
            quote_status="Quoted",
            origin_state="AK",
            origin_city="Anchorage",
            origin_zip="99501",
            origin_country="UNITED STATES",
            origin_location_name="Port of Anchorage",
            origin_address="2000 Anchorage Port Road",
            destination_state="AK",
            destination_city="Whittier",
            destination_zip="99693",
            destination_country="UNITED STATES",
            destination_location_name=None,
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        ),
        now=issued,
    )
    assert pending.sale_amount is None
    assert pending.price_confirmed is False
    assert pending.quote_status == "Working On The Price"
    with pytest.raises(PublicQuoteValidationError, match="once the price is assigned"):
        normalize_public_quote(
            _quote(
                service_type="Drayage",
                equipment_type="Container 40'",
                price_confirmed=True,
                quote_status="Working On The Price",
                origin_state="AK",
                origin_city="Anchorage",
                origin_zip="99501",
                origin_country="UNITED STATES",
                origin_location_name="Port of Anchorage",
                origin_address="2000 Anchorage Port Road",
                destination_state="AK",
                destination_city="Whittier",
                destination_zip="99693",
                destination_country="UNITED STATES",
                destination_location_name=None,
                destination_address="100 Harbor Road",
                drayage_port_side="pickup",
            ),
            now=issued,
        )


def test_equipment_follows_the_service() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    with pytest.raises(PublicQuoteValidationError, match="Equipment"):
        normalize_public_quote(_quote(equipment_type="Container 20'"), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="port"):
        normalize_public_quote(
            _quote(service_type="Drayage", equipment_type="HC", commodity=None),
            now=issued,
        )
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    quote = normalize_public_quote(_quote(commodity="Hazmat Reefer"), now=issued)
    assert quote.commodity == "Hazmat Reefer"
    with pytest.raises(PublicQuoteValidationError, match="Equipment"):
        normalize_public_quote(_quote(service_type="Local", equipment_type="Dry Van 53'"), now=issued)
    local = normalize_public_quote(
        _quote(
            service_type="Local",
            equipment_type="Truck 26",
            rate_type="Airport Transfer",
            commodity="General Cargo",
            destination_state="FL",
            destination_city="Orlando",
            destination_zip="32801",
        ),
        now=issued,
    )
    assert local.equipment_type == "Truck 26"
    assert local.rate_type == "Airport Transfer"
    bonded = normalize_public_quote(
        _quote(
            service_type="Local",
            equipment_type="Van",
            rate_type="LTL",
            commodity="Bonded",
            destination_state="FL",
            destination_city="Miami",
            destination_zip="33101",
        ),
        now=issued,
    )
    assert bonded.commodity == "Bonded"
    with pytest.raises(PublicQuoteValidationError, match="Commodity"):
        normalize_public_quote(
            _quote(
                service_type="Local",
                equipment_type="Van",
                rate_type="LTL",
                commodity="Reefer",
                destination_state="FL",
                destination_city="Miami",
                destination_zip="33101",
            ),
            now=issued,
        )
    with pytest.raises(PublicQuoteValidationError, match="Commodity"):
        normalize_public_quote(_quote(commodity="Bonded"), now=issued)
    blank_cost = normalize_public_quote(
        _quote(
            service_type="Local",
            equipment_type="Van",
            rate_type="FTL",
            commodity="Hazmat",
            destination_state="FL",
            destination_city="Miami",
            destination_zip="33101",
            cost_amount=None,
        ),
        now=issued,
    )
    assert blank_cost.cost_amount is None
    with pytest.raises(PublicQuoteValidationError, match="Florida"):
        normalize_public_quote(
            _quote(service_type="Local", equipment_type="Van", rate_type="FTL", commodity="General Cargo"),
            now=issued,
        )
    with pytest.raises(PublicQuoteValidationError, match="Rate type"):
        normalize_public_quote(_quote(service_type="Local", equipment_type="Van"), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="Rate type"):
        normalize_public_quote(_quote(rate_type="FTL"), now=issued)


def test_won_requires_service_number() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    with pytest.raises(PublicQuoteValidationError, match="Service number"):
        normalize_public_quote(_quote(quote_status="Won"), now=issued)
    won = normalize_public_quote(
        _quote(quote_status="Won", service_number="  BOL-77821  "),
        now=issued,
    )
    assert won.quote_status == "Won"
    assert won.service_number == "BOL-77821"
    quoted = normalize_public_quote(_quote(quote_status="Quoted", service_number=None), now=issued)
    assert quoted.service_number is None


def test_phone_is_optional_and_noncommercial_bdm_is_rejected() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    quote = normalize_public_quote(_quote(client_phone=None), now=issued)
    assert quote.client_phone is None
    assert quote.assigned_bdm == "JUAN ROJAS"
    with pytest.raises(PublicQuoteValidationError, match="BDM"):
        normalize_public_quote(_quote(assigned_bdm="Descartar"), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="BDM"):
        normalize_public_quote(_quote(assigned_bdm="RENTA"), now=issued)


def test_optional_equipment_accepts_blank_or_complete_dimensions() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    blank = normalize_public_quote(_quote(equipment_type="Conestoga"), now=issued)
    assert blank.length_in is None

    complete = normalize_public_quote(
        _quote(
            equipment_type="Sprinter Van",
            length_in=Decimal("120"),
            width_in=Decimal("48"),
            height_in=Decimal("50.5"),
        ),
        now=issued,
    )
    assert complete.length_in == Decimal("120.00")
    assert complete.height_in == Decimal("50.50")


def test_partial_dimensions_are_rejected() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    with pytest.raises(PublicQuoteValidationError, match="together"):
        normalize_public_quote(_quote(length_in=Decimal("10")), now=issued)


def test_issue_time_must_be_close_to_the_server_clock() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    with pytest.raises(PublicQuoteValidationError, match="current time"):
        normalize_public_quote(_quote(issued_at=issued), now=issued + timedelta(hours=3))


def test_quote_status_uses_the_current_options() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    for status in ("Quoted", "Awaiting a Response", "Pending Review", "Won", "Lost", "Cancelled"):
        overrides: dict[str, object] = {"quote_status": status}
        if status == "Won":
            overrides["service_number"] = "BOL-100"
        quote = normalize_public_quote(_quote(**overrides), now=issued)
        assert quote.quote_status == status
        if status == "Won":
            assert quote.service_number == "BOL-100"
    with pytest.raises(PublicQuoteValidationError, match="Quote status"):
        normalize_public_quote(_quote(quote_status="Pending Quotation"), now=issued)


def test_freight_quote_list_filters_keep_the_month_and_reject_unknown_lines() -> None:
    year, month, email, service = freight_quote_list_filters(
        year=2026,
        month=10,
        preparer_email=" Laura.Aguirre@quick.us ",
        service_type="FTL",
    )
    assert (year, month, email, service) == (2026, 10, "laura.aguirre@quick.us", "FTL")
    assert freight_quote_list_filters(year=2026, month=10, preparer_email=None, service_type="LTL")[3] == "LTL"
    assert freight_quote_list_filters(year=2026, month=10, preparer_email=None, service_type=None)[2:] == (
        None,
        None,
    )
    with pytest.raises(PublicQuoteValidationError, match="Business line"):
        freight_quote_list_filters(
            year=2026,
            month=10,
            preparer_email=None,
            service_type="Intermodal",
        )


def test_open_status_is_everything_except_won_lost_cancelled() -> None:
    from services.public_freight_quotes import freight_quote_is_open

    assert freight_quote_is_open("Quoted")
    assert freight_quote_is_open("Awaiting a Response")
    assert freight_quote_is_open("Pending Review")
    assert freight_quote_is_open("Working On The Price")
    assert freight_quote_is_open("Anything Else")
    assert not freight_quote_is_open("Won")
    assert not freight_quote_is_open("Lost")
    assert not freight_quote_is_open("Cancelled")


def test_month_summary_counts_every_line_user_and_status() -> None:
    summary = freight_quote_month_summary(
        [
            {
                "service_type": "Drayage",
                "preparer_email": "Laura.Aguirre@quick.us",
                "quote_status": "Won",
                "sale_amount": "1000",
            },
            {
                "service_type": "Drayage",
                "preparer_email": "juan.mesa@quick.us",
                "quote_status": "Quoted",
                "sale_amount": "250.5",
            },
            {
                "service_type": "FTL",
                "preparer_email": "laura.aguirre@quick.us",
                "quote_status": "Lost",
                "sale_amount": "400",
            },
            {
                "service_type": "Local",
                "preparer_email": "juan.mesa@quick.us",
                "quote_status": "Working On The Price",
                "sale_amount": None,
            },
        ]
    )
    assert summary["total"] == 4
    assert summary["open"] == 2
    assert summary["total_sale"] == 1650.5
    by_service = {item["key"]: item for item in summary["by_service"]}  # type: ignore[index,union-attr]
    by_preparer = {item["key"]: item["count"] for item in summary["by_preparer"]}  # type: ignore[index,union-attr]
    by_status = {item["key"]: item["count"] for item in summary["by_status"]}  # type: ignore[index,union-attr]
    assert by_service["Drayage"]["count"] == 2
    assert by_service["Drayage"]["sale"] == 1250.5
    assert by_service["FTL"]["count"] == 1
    assert by_service["Local"]["count"] == 1
    assert by_preparer["laura.aguirre@quick.us"] == 2
    assert by_preparer["juan.mesa@quick.us"] == 2
    assert "brallan.leon@quick.us" not in by_preparer
    assert by_status["Won"] == 1
    assert by_status["Working On The Price"] == 1
    assert by_status["Quoted"] == 1
    assert by_status["Lost"] == 1
    assert by_status["Cancelled"] == 0


def test_weight_and_quantity_must_be_positive() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    with pytest.raises(PublicQuoteValidationError, match="weight"):
        normalize_public_quote(_quote(weight_lb=Decimal("0")), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="weight"):
        normalize_public_quote(_quote(weight_lb=None), now=issued)
    optional = normalize_public_quote(
        _quote(
            service_type="Drayage",
            equipment_type="Container 40'",
            commodity=None,
            weight_lb=None,
            origin_state="AK",
            origin_city="Anchorage",
            origin_zip="99501",
            origin_country="UNITED STATES",
            origin_location_name="Port of Anchorage",
            origin_address="2000 Anchorage Port Road",
            destination_state="AK",
            destination_city="Whittier",
            destination_zip="99693",
            destination_country="UNITED STATES",
            destination_location_name=None,
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        ),
        now=issued,
    )
    assert optional.weight_lb is None
    with pytest.raises(PublicQuoteValidationError, match="Cost"):
        normalize_public_quote(_quote(cost_amount=Decimal("0")), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="Cost"):
        normalize_public_quote(_quote(cost_amount=None), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="Your email"):
        normalize_public_quote(_quote(preparer_email="ops@acme.com"), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="Sale value"):
        normalize_public_quote(_quote(sale_amount=Decimal("-1")), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="quantity"):
        normalize_public_quote(_quote(packaging_quantity=0), now=issued)


def test_client_submission_is_quoted_without_price_or_a_known_preparer() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    quote = normalize_public_quote(
        _quote(
            client_submitted=True,
            client_company_name="  Typed Company  ",
            preparer_email="Buyer@Customer.com",
            customer_not_in_catalog=False,
            assigned_bdm=None,
            cost_amount=Decimal("10"),
            sale_amount=Decimal("20"),
            quote_status="Won",
        ),
        now=issued,
    )
    assert quote.client_company_name == "Typed Company"
    assert quote.preparer_email == "buyer@customer.com"
    assert quote.customer_not_in_catalog is True
    assert quote.assigned_bdm is None
    assert quote.cost_amount is None
    assert quote.sale_amount is None
    assert quote.quote_status == "Quoted"
    assert quote.price_confirmed is None
    assert quote.client_submitted is True

    drayage = normalize_public_quote(
        _quote(
            client_submitted=True,
            service_type="Drayage",
            equipment_type="Container 40'",
            commodity=None,
            weight_lb=None,
            price_confirmed=False,
            sale_amount=None,
            cost_amount=None,
            quote_status="Working On The Price",
            preparer_email="buyer@customer.com",
            origin_state="AK",
            origin_city="Anchorage",
            origin_zip="99501",
            origin_country="UNITED STATES",
            origin_location_name="Port of Anchorage",
            origin_address="2000 Anchorage Port Road",
            destination_state="AK",
            destination_city="Whittier",
            destination_zip="99693",
            destination_country="UNITED STATES",
            destination_location_name=None,
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        ),
        now=issued,
    )
    assert drayage.quote_status == "Quoted"
    assert drayage.sale_amount is None
    assert drayage.price_confirmed is None
