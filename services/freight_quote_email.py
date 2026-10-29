"""Email the preparer after a freight quote is stored."""

from __future__ import annotations

import logging
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from services.auth_email import email_configured, send_plain_email
from services.public_freight_quotes import NormalizedPublicQuote, StoredPublicQuote

logger = logging.getLogger(__name__)

_EASTERN = ZoneInfo("America/New_York")


def notify_freight_quote_created(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> None:
    """Send the stored quote to the preparer. A mail failure does not undo the quote."""
    if not email_configured():
        logger.warning(
            "Freight quote %s stored without email because SMTP is not configured",
            stored.quote_number,
        )
        return
    to_addr, subject, body = quote_created_message(quote, stored)
    try:
        send_plain_email(to_addr=to_addr, subject=subject, body=body)
    except Exception:
        logger.exception("Could not email freight quote %s to %s", stored.quote_number, to_addr)


def quote_created_message(
    quote: NormalizedPublicQuote,
    stored: StoredPublicQuote,
) -> tuple[str, str, str]:
    """Recipient, subject, and plain-text body for a newly stored quote."""
    subject = f"Quick Control Tower — quote {stored.quote_number}"
    if quote.service_type == "Drayage" and quote.sale_amount is not None:
        return quote.preparer_email, subject, _drayage_body(quote)
    lines = [
        "A freight quote was registered in Quick Control Tower.",
        "",
        f"Quote number: {stored.quote_number}",
        f"Issued: {_when(stored.issued_at)}",
        f"Valid until: {_when(stored.valid_until)}",
        f"Status: {quote.quote_status}",
        "",
        "Customer",
        f"Company: {quote.client_company_name}",
        f"Company email: {quote.client_email}",
        f"Phone: {quote.client_phone or '—'}",
        f"Your email: {quote.preparer_email}",
        f"BDM: {quote.assigned_bdm or '—'}",
        "",
        "Route",
        f"Service: {quote.service_type}",
        f"Port side: {quote.drayage_port_side or '—'}",
        f"Pickup: {_place(quote, 'origin')}",
        f"Delivery: {_place(quote, 'destination')}",
        "",
        "Cargo",
        f"Equipment: {quote.equipment_type}",
        f"Rate type: {quote.rate_type or '—'}",
        f"Commodity: {quote.commodity or '—'}",
        f"Weight: {quote.weight_lb} lb",
        f"Dimensions (L x W x H in): {_dimensions(quote)}",
        f"Packaging: {quote.packaging_quantity} {quote.packaging_type}",
        f"Special requirements: {quote.special_requirements or '—'}",
        "",
        "Amounts",
        f"Cost: {_usd(quote.cost_amount)}",
        f"Sale value: {_usd(quote.sale_amount)}",
    ]
    return quote.preparer_email, subject, "\n".join(lines) + "\n"


def _drayage_body(quote: NormalizedPublicQuote) -> str:
    rule = "-" * 100
    lines = [
        "Good day,",
        "",
        "Thank you for reaching out!",
        "",
        "We\u2019re pleased to share our best rate for the requested movement. Please review the details below and feel free to contact us with any questions. We\u2019ll be happy to assist you further.",
        "",
        rule,
        "Service Details",
        "",
        f"Route: {_route_place(quote, 'origin')} \u2192 {_route_place(quote, 'destination')}",
        f"All-In Rate: USD {_usd(quote.sale_amount)}",
        "",
        "Includes:",
        _included_equipment(quote),
        "Fuel surcharge (FSC)",
        "1 chassis",
        "1 hour of free waiting time",
        rule,
        "Additional Charges (if applicable)",
        "",
        "Chassis: $50.00/day (min 2 days out of Miami)",
        "Chassis Split: $110.00 (per occurrence \u2013 for ramp movements)",
        "Storage: $60.00/per Day",
        "Detention: 1 hour free \u2192 $100.00/hour after",
        "Pre-pull: $180.00 (if needed)",
        "Reefer: $180.00",
        "Hazmat: $180.00",
        "Overweight: $150.00 (20' over 32k lbs / 40' over 44k lbs)",
        "Tri-axle: $90.00/day",
        "Applies to 20\u2019 over 38,000 lbs or 40\u2019 over 46,000 lbs",
        "Export Fee (FIT,PEV) (Export Fee + Admin Fee)",
        "Others: Layover, Terminal Fees, tolls and scale tickets may apply**",
        rule,
        "\U0001f4cc This rate is subject to availability and confirmation at the time of booking.",
        "",
        "Looking forward to your feedback!",
    ]
    return "\n".join(lines) + "\n"


def _route_place(quote: NormalizedPublicQuote, side: str) -> str:
    """City and state. The side that is not the port also shows its ZIP."""
    city = getattr(quote, f"{side}_city")
    state = getattr(quote, f"{side}_state")
    place = f"{city}, {state}"
    inland = {"pickup": "destination", "delivery": "origin"}.get(quote.drayage_port_side or "")
    if side != inland:
        return place
    zip_code = str(getattr(quote, f"{side}_zip") or "").strip()
    return f"{place} {zip_code}" if zip_code else place


_EQUIPMENT_INCLUDE = {
    "Container 20'": "20' dry container (DRY)",
    "Container 40'": "40' dry container (DRY)",
    "HC": "High cube container (HC)",
    "Flat Rack": "Flat rack",
    "OGG": "Open top container (OGG)",
}


def _included_equipment(quote: NormalizedPublicQuote) -> str:
    equipment = quote.equipment_type
    line = _EQUIPMENT_INCLUDE.get(equipment, equipment)
    flags = {part.strip() for part in (quote.commodity or "").split(",") if part.strip()}
    if "Reefer" not in flags:
        return line
    if "dry container (DRY)" in line:
        return line.replace("dry container (DRY)", "reefer container (REEFER)")
    if equipment == "HC":
        return "High cube reefer container (REEFER)"
    return f"{line} (REEFER)"


def _when(value: datetime) -> str:
    return value.astimezone(_EASTERN).strftime("%b %d, %Y, %I:%M %p %Z")


def _usd(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"${value:,.2f}"


def _dimensions(quote: NormalizedPublicQuote) -> str:
    if quote.length_in is None or quote.width_in is None or quote.height_in is None:
        return "—"
    return f"{quote.length_in} x {quote.width_in} x {quote.height_in}"


def _place(quote: NormalizedPublicQuote, side: str) -> str:
    city = getattr(quote, f"{side}_city")
    state = getattr(quote, f"{side}_state")
    zip_code = getattr(quote, f"{side}_zip")
    country = getattr(quote, f"{side}_country")
    name = getattr(quote, f"{side}_location_name")
    address = getattr(quote, f"{side}_address")
    geo = ", ".join(part for part in (city, state, zip_code) if part)
    if country:
        geo = f"{geo}, {country}" if geo else country
    parts = [part for part in (name, address, geo) if part]
    return " — ".join(parts) if parts else "—"
