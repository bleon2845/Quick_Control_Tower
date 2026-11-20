"""Email the preparer after a freight quote is stored."""

from __future__ import annotations

import html
import logging
import re
from datetime import datetime
from decimal import Decimal
from email.message import EmailMessage
from typing import NamedTuple
from urllib.parse import quote
from zoneinfo import ZoneInfo

from services.auth_email import email_configured, send_email_message
from services.freight_quote_notifications import QuoteNoticeSetting, load_quote_notification
from services.public_freight_quotes import NormalizedPublicQuote, StoredPublicQuote

logger = logging.getLogger(__name__)

_EASTERN = ZoneInfo("America/New_York")
_INK = "#0A0A0A"
_YELLOW = "#FDD402"
_CREAM = "#F4F1E8"
_PAPER = "#F7F4EC"


class QuoteEmail(NamedTuple):
    recipients: tuple[str, ...]
    subject: str
    body: str
    html: str | None


def notify_freight_quote_created(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> None:
    """Send the stored quote. A mail failure does not undo the quote."""
    if not email_configured():
        logger.warning(
            "Freight quote %s stored without email because SMTP is not configured",
            stored.quote_number,
        )
        return
    notice = quote_created_message(quote, stored, load_quote_notification(quote.service_type))
    try:
        deliver_quote_email(
            recipients=notice.recipients,
            subject=notice.subject,
            body=notice.body,
            html=notice.html,
        )
    except Exception:
        logger.exception(
            "Could not email freight quote %s to %s",
            stored.quote_number,
            ", ".join(notice.recipients),
        )


def deliver_quote_email(
    *,
    recipients: tuple[str, ...],
    subject: str,
    body: str,
    html: str | None,
) -> None:
    """Send one message to every recipient. HTML is added for the corporate notice."""
    if not recipients:
        return
    message = EmailMessage()
    message["Subject"] = subject
    message["To"] = ", ".join(recipients)
    message.set_content(body)
    if html:
        message.add_alternative(html, subtype="html")
    send_email_message(message)


def quote_created_message(
    quote: NormalizedPublicQuote,
    stored: StoredPublicQuote,
    setting: QuoteNoticeSetting | None = None,
) -> QuoteEmail:
    """Recipients, subject, plain text, and corporate HTML when the service is not Drayage."""
    notice = setting or QuoteNoticeSetting()
    recipients = _recipients(quote, notice)
    if quote.service_type == "Drayage" and quote.sale_amount is not None:
        subject = (quote.email_subject or "").strip() or f"Quick Control Tower — quote {stored.quote_number}"
        return QuoteEmail(recipients, subject, _drayage_body(quote), None)
    if quote.service_type == "Drayage":
        subject = (quote.email_subject or "").strip() or f"Quick Control Tower — quote {stored.quote_number}"
        return QuoteEmail(recipients, subject, _detail_text(quote, stored), None)
    subject = _standard_subject(quote, stored)
    body = _standard_text(quote, stored)
    return QuoteEmail(recipients, subject, body, _standard_html(quote, stored))


def _recipients(quote: NormalizedPublicQuote, setting: QuoteNoticeSetting) -> tuple[str, ...]:
    ordered = [quote.preparer_email]
    for email in setting.recipients:
        if email not in ordered:
            ordered.append(email)
    return tuple(ordered)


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


def _standard_subject(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> str:
    return (
        f"Your {quote.service_type} rate {quote.origin_city} \u2192 {quote.destination_city}: "
        f"{_usd(quote.sale_amount)} (Quote {stored.quote_number})"
    )


def _standard_text(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> str:
    pickup_geo, pickup_detail = _stop_lines(quote, "origin")
    delivery_geo, delivery_detail = _stop_lines(quote, "destination")
    valid = stored.valid_until.astimezone(_EASTERN)
    lines = [
        f"Your freight quote is ready, {quote.client_company_name}",
        "",
        (
            f"Thank you for your request. Here is our all-in rate for your {quote.service_type} "
            f"shipment from {quote.origin_city} to {quote.destination_city}."
        ),
        "",
        f"Quote: {stored.quote_number}",
        f"All-In Rate (USD): {_usd(quote.sale_amount)}",
        f"Valid for 72 hours: until {valid.strftime('%b %d, %Y')} {_clock(valid)}",
        "",
        "Route",
        f"Pickup: {pickup_geo}",
        pickup_detail,
        f"Delivery: {delivery_geo}",
        delivery_detail,
        "",
        "Shipment",
        f"Service: {quote.service_type}",
        f"Equipment: {quote.equipment_type}",
        f"Commodity: {quote.commodity or '—'}",
        f"Packaging: {quote.packaging_quantity} {quote.packaging_type}",
        f"Dimensions: {_dimensions(quote)}",
        f"Weight: {_weight_label(quote.weight_lb)}",
        f"Special requirements: {quote.special_requirements or '—'}",
        "",
        f"Prepared for: {quote.client_company_name}, {quote.client_email}, {quote.client_phone or '—'}",
        f"Your contact: {_contact_name(quote.preparer_email)}, {quote.preparer_email}",
        "",
        "This rate is subject to availability and confirmation at the time of booking. "
        "Additional charges may apply if the shipment changes.",
    ]
    return "\n".join(line for line in lines if line is not None) + "\n"


def _standard_html(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> str:
    pickup_geo, pickup_detail = _stop_lines(quote, "origin")
    delivery_geo, delivery_detail = _stop_lines(quote, "destination")
    valid = stored.valid_until.astimezone(_EASTERN)
    company = html.escape(quote.client_company_name)
    number = html.escape(stored.quote_number)
    service = html.escape(quote.service_type)
    intro = (
        f"Thank you for your request. Here is our all-in rate for your {service} shipment "
        f"from {html.escape(quote.origin_city)} to {html.escape(quote.destination_city)}."
    )
    accept = _mailto(quote.preparer_email, f"Accept quote {stored.quote_number}")
    question = _mailto(quote.preparer_email, f"Question about quote {stored.quote_number}")
    phone = html.escape(quote.client_phone or "—")
    contact = html.escape(_contact_name(quote.preparer_email))
    preparer = html.escape(quote.preparer_email)
    return f"""<!DOCTYPE html>
<html>
<body style="margin:0;background:{_CREAM};color:{_INK};font-family:'Segoe UI',Arial,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{_CREAM};padding:24px 12px;">
    <tr><td align="center">
      <table role="presentation" width="640" cellpadding="0" cellspacing="0" style="max-width:640px;background:#ffffff;border:1px solid #e6e1d6;">
        <tr><td style="border-left:6px solid {_YELLOW};padding:28px 32px 24px;">
          <div style="font-size:12px;letter-spacing:0.14em;font-weight:700;color:#6b6560;">QUICK &nbsp;|&nbsp; Quote {number}</div>
          <h1 style="margin:16px 0 8px;font-size:28px;line-height:1.2;font-weight:700;color:{_INK};">Your freight quote is ready, {company}</h1>
          <p style="margin:0 0 22px;font-size:15px;line-height:1.5;color:#3f3c36;">{intro}</p>
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 26px;">
            <tr>
              <td width="48%" style="background:{_INK};padding:16px 18px;vertical-align:top;">
                <div style="font-size:11px;letter-spacing:0.08em;text-transform:uppercase;color:#c8c2b4;">All-In Rate (USD)</div>
                <div style="margin-top:6px;font-size:32px;font-weight:700;color:{_YELLOW};">{html.escape(_usd(quote.sale_amount))}</div>
              </td>
              <td width="4%"></td>
              <td width="48%" style="background:{_PAPER};padding:16px 18px;vertical-align:top;">
                <div style="font-size:11px;letter-spacing:0.08em;text-transform:uppercase;color:#8a8478;">Valid For 72 Hours</div>
                <div style="margin-top:8px;font-size:18px;font-weight:700;color:{_INK};">Until {html.escape(valid.strftime('%b %d, %Y'))}</div>
                <div style="margin-top:2px;font-size:14px;color:#3f3c36;">{html.escape(_clock(valid))}</div>
              </td>
            </tr>
          </table>
          <h2 style="margin:0 0 12px;font-size:18px;">Route</h2>
          <table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 22px;">
            <tr>
              <td style="padding:0 12px 12px 0;vertical-align:top;color:{_INK};font-size:16px;">&#9679;</td>
              <td style="padding:0 0 12px;vertical-align:top;">
                <div style="font-size:12px;color:#8a8478;">Pickup</div>
                <div style="font-size:16px;font-weight:700;">{html.escape(pickup_geo)}</div>
                <div style="font-size:14px;color:#3f3c36;">{html.escape(pickup_detail) or '&nbsp;'}</div>
              </td>
            </tr>
            <tr>
              <td style="padding:0 12px 0 0;vertical-align:top;color:{_YELLOW};font-size:16px;">&#9679;</td>
              <td style="vertical-align:top;">
                <div style="font-size:12px;color:#8a8478;">Delivery</div>
                <div style="font-size:16px;font-weight:700;">{html.escape(delivery_geo)}</div>
                <div style="font-size:14px;color:#3f3c36;">{html.escape(delivery_detail) or '&nbsp;'}</div>
              </td>
            </tr>
          </table>
          <h2 style="margin:0 0 8px;font-size:18px;">Shipment</h2>
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid #efeae0;">
            {_shipment_row(("Service", quote.service_type), ("Equipment", quote.equipment_type), ("Commodity", quote.commodity or "—"))}
            {_shipment_row(("Packaging", f"{quote.packaging_quantity} {quote.packaging_type}"), ("Dimensions", _dimensions(quote)), ("Weight", _weight_label(quote.weight_lb)))}
          </table>
          <div style="padding:12px 0 18px;border-bottom:1px solid #efeae0;">
            <div style="font-size:12px;color:#8a8478;">Special Requirements</div>
            <div style="margin-top:4px;font-size:14px;">{html.escape(quote.special_requirements or "—")}</div>
          </div>
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:18px 0;background:#f6f5f1;">
            <tr><td style="padding:14px 16px;font-size:14px;line-height:1.5;">
              <div><strong>Prepared for:</strong> {company}, {html.escape(quote.client_email)}, {phone}</div>
              <div><strong>Your contact:</strong> {contact}, {preparer}</div>
            </td></tr>
          </table>
          <table role="presentation" cellpadding="0" cellspacing="0">
            <tr>
              <td style="background:{_YELLOW};border-radius:2px;">
                <a href="{accept}" style="display:inline-block;padding:12px 18px;font-size:14px;font-weight:700;color:{_INK};text-decoration:none;">Accept This Rate</a>
              </td>
              <td width="10"></td>
              <td style="border:1px solid {_INK};border-radius:2px;">
                <a href="{question}" style="display:inline-block;padding:11px 18px;font-size:14px;font-weight:700;color:{_INK};text-decoration:none;">Ask A Question</a>
              </td>
            </tr>
          </table>
        </td></tr>
        <tr><td style="background:{_INK};padding:16px 32px;color:#ffffff;font-size:13px;line-height:1.45;">
          This rate is subject to availability and confirmation at the time of booking. Additional charges may apply if the shipment changes.
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def _shipment_row(*cells: tuple[str, str]) -> str:
    columns = "".join(
        "<td style=\"width:33%;padding:12px 8px 12px 0;vertical-align:top;border-bottom:1px solid #efeae0;\">"
        f"<div style=\"font-size:12px;color:#8a8478;\">{html.escape(label)}</div>"
        f"<div style=\"margin-top:4px;font-size:15px;font-weight:700;\">{html.escape(value)}</div>"
        "</td>"
        for label, value in cells
    )
    return f"<tr>{columns}</tr>"


def _stop_lines(quote: NormalizedPublicQuote, side: str) -> tuple[str, str]:
    city = getattr(quote, f"{side}_city")
    state = getattr(quote, f"{side}_state")
    zip_code = getattr(quote, f"{side}_zip")
    geo = f"{city}, {state}"
    if zip_code:
        geo = f"{geo} {zip_code}"
    detail = ", ".join(
        part
        for part in (
            str(getattr(quote, f"{side}_location_name") or "").strip(),
            str(getattr(quote, f"{side}_address") or "").strip(),
        )
        if part
    )
    return geo, detail


def _contact_name(email: str) -> str:
    local = email.split("@", 1)[0]
    parts = [part for part in re.split(r"[._-]+", local) if part]
    return " ".join(part[:1].upper() + part[1:] for part in parts) or email


def _mailto(address: str, subject: str) -> str:
    return f"mailto:{address}?subject={quote(subject)}"


def _clock(value: datetime) -> str:
    return value.strftime("%I:%M %p").lstrip("0") + " " + value.tzname()


def _weight_label(value: Decimal | None) -> str:
    if value is None:
        return "—"
    if value == value.to_integral_value():
        return f"{int(value):,} lb"
    return f"{value:,.2f} lb"


def _detail_text(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> str:
    lines = [f"{label}: {value}" for label, value in _detail_fields(quote, stored)]
    return "\n".join(lines) + "\n"


def _detail_fields(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> list[tuple[str, str]]:
    weight = f"{quote.weight_lb} lb" if quote.weight_lb is not None else "—"
    return [
        ("Quote number", stored.quote_number),
        ("Subject", quote.email_subject or "—"),
        ("Issued", _when(stored.issued_at)),
        ("Valid until", _when(stored.valid_until)),
        ("Status", quote.quote_status),
        ("Service number", quote.service_number or "—"),
        ("Company", quote.client_company_name),
        ("Company email", quote.client_email),
        ("Phone", quote.client_phone or "—"),
        ("Your email", quote.preparer_email),
        ("BDM", quote.assigned_bdm or "—"),
        ("Service", quote.service_type),
        ("Rate type", quote.rate_type or "—"),
        ("Port side", quote.drayage_port_side or "—"),
        ("Pickup", _place(quote, "origin")),
        ("Delivery", _place(quote, "destination")),
        ("Equipment", quote.equipment_type),
        ("Commodity", quote.commodity or "—"),
        ("Weight", weight),
        ("Dimensions (L x W x H in)", _dimensions(quote)),
        ("Packaging", f"{quote.packaging_quantity} {quote.packaging_type}"),
        ("Special requirements", quote.special_requirements or "—"),
        ("Cost", _usd(quote.cost_amount)),
        ("Sale value", _usd(quote.sale_amount)),
    ]


def _when(value: datetime) -> str:
    return value.astimezone(_EASTERN).strftime("%b %d, %Y, %I:%M %p %Z")


def _usd(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"${value:,.2f}"


def _measure(value: Decimal) -> str:
    text = f"{value:f}".rstrip("0").rstrip(".")
    return text or "0"


def _dimensions(quote: NormalizedPublicQuote) -> str:
    if quote.length_in is None or quote.width_in is None or quote.height_in is None:
        return "—"
    return f"{_measure(quote.length_in)} x {_measure(quote.width_in)} x {_measure(quote.height_in)} in"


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
