from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from services.freight_quote_email import _included_equipment, notify_freight_quote_created, quote_created_message
from services.freight_quote_notifications import QuoteNoticeSetting, parse_notice_recipients
from services.public_freight_quotes import (
    PublicQuoteInput,
    PublicQuoteValidationError,
    StoredPublicQuote,
    normalize_public_quote,
)

UTC = timezone.utc


def _stored() -> tuple[object, StoredPublicQuote]:
    payload = PublicQuoteInput(
        issued_at=datetime(2026, 10, 1, 16, 7, tzinfo=UTC),
        client_company_name="Acme Logistics",
        client_email="ops@acme.com",
        preparer_email="laura.aguirre@quick.us",
        client_phone="+1 3055550100",
        customer_not_in_catalog=True,
        assigned_bdm="Juan Rojas",
        origin_state="FL",
        origin_city="Miami",
        origin_zip="33101",
        destination_state="TX",
        destination_city="Dallas",
        destination_zip="75201",
        origin_country=None,
        origin_location_name=None,
        origin_address=None,
        destination_country=None,
        destination_location_name=None,
        destination_address=None,
        drayage_port_side=None,
        service_type="FTL",
        equipment_type="Reefer",
        rate_type=None,
        commodity="Reefer",
        weight_lb=Decimal("42000"),
        length_in=None,
        width_in=None,
        height_in=None,
        packaging_type="Pallet",
        packaging_quantity=12,
        special_requirements="Keep at 34 F",
        cost_amount=Decimal("1500"),
        sale_amount=Decimal("1890.50"),
        quote_status="Quoted",
    )
    quote = normalize_public_quote(payload, now=datetime(2026, 10, 1, 16, 7, tzinfo=UTC))
    stored = StoredPublicQuote(
        quote_number="QCT-20261001-00007",
        issued_at=quote.issued_at,
        valid_until=quote.valid_until,
    )
    return quote, stored


def test_quote_email_goes_to_the_preparer_with_the_stored_details() -> None:
    quote, stored = _stored()
    message = quote_created_message(quote, stored)

    assert message.recipients == ("laura.aguirre@quick.us",)
    assert message.subject == "Your FTL rate Miami → Dallas: $1,890.50 (Quote QCT-20261001-00007)"
    assert "Your freight quote is ready, Acme Logistics" in message.body
    assert "QCT-20261001-00007" in message.body
    assert "ops@acme.com" in message.body
    assert "Miami, FL 33101" in message.body
    assert "Dallas, TX 75201" in message.body
    assert "Laura Aguirre" in message.body
    assert "$1,890.50" in message.body
    assert "Keep at 34 F" in message.body
    assert "Accept This Rate" in (message.html or "")
    assert "Ask A Question" in (message.html or "")
    assert message.html is not None
    assert "#FDD402" in message.html
    assert "#0A0A0A" in message.html
    assert stored.valid_until - stored.issued_at == timedelta(hours=72)


def test_extra_recipients_are_copied_and_the_message_stays_standard() -> None:
    quote, stored = _stored()
    named = replace(quote, email_subject="Miami van Thursday")
    message = quote_created_message(
        named,
        stored,
        QuoteNoticeSetting(message="Please confirm this lane.", recipients=("ops@quick.us", "laura.aguirre@quick.us")),
    )
    assert message.subject == "Your FTL rate Miami → Dallas: $1,890.50 (Quote QCT-20261001-00007)"
    assert message.recipients == ("laura.aguirre@quick.us", "ops@quick.us")
    assert "Please confirm this lane." not in message.body
    assert message.html is not None and "Please confirm this lane." not in message.html


def test_notice_recipients_reject_an_invalid_address() -> None:
    assert parse_notice_recipients("Ops@Quick.us, ops@quick.us\nmaria.ferrer@quick.us") == (
        "ops@quick.us",
        "maria.ferrer@quick.us",
    )
    with pytest.raises(PublicQuoteValidationError):
        parse_notice_recipients("not-an-email")


def test_drayage_email_uses_the_rate_message() -> None:
    payload = PublicQuoteInput(
        issued_at=datetime(2026, 10, 1, 16, 7, tzinfo=UTC),
        client_company_name="Acme Logistics",
        client_email="ops@acme.com",
        preparer_email="laura.aguirre@quick.us",
        client_phone="+1 3055550100",
        customer_not_in_catalog=True,
        assigned_bdm="Juan Rojas",
        origin_state="FL",
        origin_city="Miami",
        origin_zip="33101",
        destination_state="FL",
        destination_city="Miami",
        destination_zip="33132",
        origin_country="UNITED STATES",
        origin_location_name="Port of Miami",
        origin_address="1015 North America Way",
        destination_country="United States",
        destination_location_name=None,
        destination_address="100 Harbor Road",
        drayage_port_side="pickup",
        service_type="Drayage",
        equipment_type="Container 40'",
        rate_type=None,
        commodity="General Cargo",
        weight_lb=Decimal("42000"),
        length_in=None,
        width_in=None,
        height_in=None,
        packaging_type="Pallet",
        packaging_quantity=1,
        special_requirements=None,
        cost_amount=Decimal("400"),
        sale_amount=Decimal("470"),
        quote_status="Quoted",
        price_confirmed=True,
    )
    quote = normalize_public_quote(payload, now=datetime(2026, 10, 1, 16, 7, tzinfo=UTC))
    stored = StoredPublicQuote(
        quote_number="QCT-20261001-00008",
        issued_at=quote.issued_at,
        valid_until=quote.valid_until,
    )
    message = quote_created_message(quote, stored)
    body = message.body
    assert message.html is None
    assert message.recipients == ("laura.aguirre@quick.us",)

    assert "Good day," in body
    assert "Route: Miami, FL → Miami, FL 33132" in body
    delivery_side = replace(quote, drayage_port_side="delivery")
    assert "Route: Miami, FL 33101 → Miami, FL" in quote_created_message(delivery_side, stored).body
    assert "All-In Rate: USD $470.00" in body
    assert "40' dry container (DRY)" in body
    assert _included_equipment(replace(quote, equipment_type="Container 20'")) == "20' dry container (DRY)"
    assert _included_equipment(replace(quote, equipment_type="HC")) == "High cube container (HC)"
    assert _included_equipment(replace(quote, equipment_type="Flat Rack")) == "Flat rack"
    assert _included_equipment(replace(quote, equipment_type="OGG")) == "Open top container (OGG)"
    assert _included_equipment(replace(quote, commodity="Reefer")) == "40' reefer container (REEFER)"
    assert "Fuel surcharge (FSC)" in body
    assert "1 hour of free waiting time" in body
    assert "Chassis: $50.00/day (min 2 days out of Miami)" in body
    assert "Pre-pull: $180.00 (if needed)" in body
    assert "Reefer: $180.00" in body
    assert "Hazmat: $180.00" in body
    assert "Applies to 20’ over 38,000 lbs or 40’ over 46,000 lbs" in body
    assert "This rate is subject to availability and confirmation at the time of booking." in body
    assert "Acme Logistics" not in body


def test_notify_skips_send_when_smtp_is_not_configured(monkeypatch) -> None:
    quote, stored = _stored()
    calls: list[str] = []
    monkeypatch.setattr("services.freight_quote_email.email_configured", lambda: False)
    monkeypatch.setattr(
        "services.freight_quote_email.load_quote_notification",
        lambda _service: QuoteNoticeSetting(),
    )
    monkeypatch.setattr(
        "services.freight_quote_email.deliver_quote_email",
        lambda **kwargs: calls.append(",".join(kwargs["recipients"])),
    )

    notify_freight_quote_created(quote, stored)

    assert calls == []


def test_notify_sends_and_keeps_going_when_smtp_fails(monkeypatch) -> None:
    quote, stored = _stored()
    monkeypatch.setattr("services.freight_quote_email.email_configured", lambda: True)
    sent: list[str] = []

    def fail(**kwargs: object) -> None:
        sent.append(",".join(kwargs["recipients"]))  # type: ignore[arg-type]
        raise RuntimeError("mailbox unavailable")

    monkeypatch.setattr(
        "services.freight_quote_email.load_quote_notification",
        lambda _service: QuoteNoticeSetting(),
    )
    monkeypatch.setattr("services.freight_quote_email.deliver_quote_email", fail)

    notify_freight_quote_created(quote, stored)

    assert sent == ["laura.aguirre@quick.us"]


def _client_quote(service: str):
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    payload = dict(
        issued_at=issued,
        client_company_name="Visitor Freight",
        client_email="visitor@example.com",
        preparer_email="visitor@example.com",
        client_phone="305-555-0199",
        customer_not_in_catalog=False,
        assigned_bdm="Someone",
        origin_state="FL",
        origin_city="Miami",
        origin_zip="33101",
        destination_state="FL" if service == "Local" else "TX",
        destination_city="Orlando" if service == "Local" else "Dallas",
        destination_zip="32801" if service == "Local" else "75201",
        origin_country=None,
        origin_location_name=None,
        origin_address=None,
        destination_country=None,
        destination_location_name=None,
        destination_address=None,
        drayage_port_side=None,
        service_type=service,
        equipment_type="Dry Van 53'",
        rate_type=None,
        commodity="General Cargo",
        weight_lb=Decimal("1000"),
        length_in=None,
        width_in=None,
        height_in=None,
        packaging_type="Pallet",
        packaging_quantity=2,
        special_requirements="Visitor wrote this",
        cost_amount=Decimal("10"),
        sale_amount=Decimal("20"),
        quote_status="Won",
        email_subject="Please use my subject",
        client_submitted=True,
    )
    if service == "Local":
        payload.update(equipment_type="Van", rate_type="FTL", commodity="General Cargo")
    if service == "Drayage":
        payload.update(
            equipment_type="Container 40'",
            commodity=None,
            weight_lb=None,
            origin_country="UNITED STATES",
            origin_location_name="Port of Miami",
            origin_address="1015 North America Way",
            destination_state="FL",
            destination_city="Doral",
            destination_zip="33166",
            destination_country="UNITED STATES",
            destination_address="2500 NW 79th Ave",
            drayage_port_side="pickup",
        )
    quote = normalize_public_quote(PublicQuoteInput(**payload), now=issued)
    stored = StoredPublicQuote(
        quote_number="QCT-20261001-00011",
        issued_at=quote.issued_at,
        valid_until=quote.valid_until,
    )
    return quote, stored


@pytest.mark.parametrize("service", ["FTL", "LTL", "Local", "Drayage"])
@pytest.mark.parametrize("recipients", [(), ("team@quick.us", "visitor@example.com")])
def test_client_request_notice_stays_with_the_team(service: str, recipients: tuple[str, ...], monkeypatch) -> None:
    quote, stored = _client_quote(service)
    message = quote_created_message(quote, stored, QuoteNoticeSetting(recipients=recipients))
    assert message.subject == "New quote request QCT-20261001-00011"
    assert "visitor@example.com" not in message.recipients
    assert message.html is None
    assert "Your freight quote is ready" not in message.body
    assert "Accept This Rate" not in message.body
    assert "72" not in message.body
    assert "$" not in message.body
    assert "Please use my subject" not in message.subject
    assert "Visitor Freight" in message.body
    assert "Miami" in message.body
    assert service in message.body

    sent: list[tuple[str, ...]] = []
    monkeypatch.setattr("services.freight_quote_email.email_configured", lambda: True)
    monkeypatch.setattr(
        "services.freight_quote_email.load_quote_notification",
        lambda _service: QuoteNoticeSetting(recipients=recipients),
    )
    monkeypatch.setattr(
        "services.freight_quote_email.deliver_quote_email",
        lambda **kwargs: sent.append(kwargs["recipients"]),
    )
    notify_freight_quote_created(quote, stored)
    if recipients == ():
        assert sent == []
    else:
        assert sent == [("team@quick.us",)]
