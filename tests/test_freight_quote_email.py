from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from services.freight_quote_email import _included_equipment, notify_freight_quote_created, quote_created_message
from services.public_freight_quotes import (
    PublicQuoteInput,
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
    to_addr, subject, body = quote_created_message(quote, stored)

    assert to_addr == "laura.aguirre@quick.us"
    assert subject == "Quick Control Tower — quote QCT-20261001-00007"
    assert "QCT-20261001-00007" in body
    assert "Acme Logistics" in body
    assert "ops@acme.com" in body
    assert "Miami, FL, 33101" in body
    assert "Dallas, TX, 75201" in body
    assert "FTL" in body
    assert "Quoted" in body
    assert "$1,500.00" in body
    assert "$1,890.50" in body
    assert "Keep at 34 F" in body
    assert stored.valid_until - stored.issued_at == timedelta(hours=72)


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
    _to, _subject, body = quote_created_message(quote, stored)

    assert "Good day," in body
    assert "Route: Miami, FL → Miami, FL 33132" in body
    delivery_side = replace(quote, drayage_port_side="delivery")
    assert "Route: Miami, FL 33101 → Miami, FL" in quote_created_message(delivery_side, stored)[2]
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
        "services.freight_quote_email.send_plain_email",
        lambda **kwargs: calls.append(kwargs["to_addr"]),
    )

    notify_freight_quote_created(quote, stored)

    assert calls == []


def test_notify_sends_and_keeps_going_when_smtp_fails(monkeypatch) -> None:
    quote, stored = _stored()
    monkeypatch.setattr("services.freight_quote_email.email_configured", lambda: True)
    sent: list[str] = []

    def fail(**kwargs: object) -> None:
        sent.append(str(kwargs["to_addr"]))
        raise RuntimeError("mailbox unavailable")

    monkeypatch.setattr("services.freight_quote_email.send_plain_email", fail)

    notify_freight_quote_created(quote, stored)

    assert sent == ["laura.aguirre@quick.us"]
