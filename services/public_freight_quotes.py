"""Public freight quote registration.

Quotes are stored in ``usa_operation.public_freight_quotes``.
The quote number is assigned by the database sequence.
Validity is always 72 hours after the customer's issue timestamp.
Origin and destination options come from enabled rows in ``public_quote_locations``.
US ZIP codes are loaded from ``data/us_zip_codes.csv`` (GeoNames, geonames.org).
Primus lanes add any extra city or Canadian postal code already in use.
"""

from __future__ import annotations

import csv
import logging
import re
import threading
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import text

from services.database import engine

logger = logging.getLogger(__name__)

QUOTE_VALIDITY = timedelta(hours=72)
ISSUED_AT_TOLERANCE = timedelta(hours=2)
MAX_WEIGHT_LB = Decimal("200000")
MAX_DIMENSION_IN = Decimal("1200")
MAX_MONEY_USD = Decimal("99999999.99")
MAX_PACKAGING_QUANTITY = 99_999

SERVICE_TYPES = ("FTL", "LTL", "Local", "Drayage")
# Historical aliases: PTL rolls into LTL; Intermodal is dropped from By Business Line.
_SERVICE_TYPE_ALIASES = {"PTL": "LTL"}
_SERVICE_TYPES_HIDDEN = frozenset({"Intermodal", "PTL"})
EQUIPMENT_TYPES = (
    "Dry Van 53'",
    "Reefer",
    "Flatbed",
    "Step Deck",
    "Lowboy",
    "RGN",
    "Sprinter Van",
    "Box Truck",
    "Conestoga",
)
COMMODITIES = ("General Cargo", "Hazmat", "Hazmat Reefer", "Reefer", "Product")
LOCAL_COMMODITIES = ("General Cargo", "Bonded", "Hazmat")
DRAYAGE_EQUIPMENT = ("Container 20'", "Container 40'", "HC", "Flat Rack", "OGG")
LOCAL_EQUIPMENT = ("Flatbed", "Trailer", "Truck 26", "Van")
LOCAL_RATE_TYPES = ("Dedicated / Distribution", "LTL", "Airport Transfer", "FTL")
DRAYAGE_FLAGS = ("General Cargo", "Bonded", "Hazmat", "Reefer", "Overweight", "Residential", "Pre-pull", "Tri-axle")
NON_COMMERCIAL_ASSIGNED_BDM = frozenset({"DESCARTAR", "RENTA"})
PACKAGING_TYPES = ("Pallet", "Boxes", "Skids", "Drums", "Crates")
QUOTE_STATUSES = (
    "Quoted",
    "Awaiting a Response",
    "Pending Review",
    "Won",
    "Lost",
    "Cancelled",
)
PRICE_PENDING_STATUS = "Working On The Price"
CLOSED_QUOTE_STATUSES = frozenset({"Won", "Lost", "Cancelled"})
LOCAL_STATE = "FL"
PORT_SIDES = ("pickup", "delivery")
_CA_PROVINCES = frozenset(
    {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
)
PREPARER_EMAILS = (
    "laura.aguirre@quick.us",
    "brallan.leon@quick.us",
    "juan.mesa@quick.us",
    "maria.ferrer@quick.us",
    "maribel.acosta@quick.us",
    "santiago.dossman@quick.us",
)
# Still a valid preparer on the form. Hidden from the quote-list user card and filter.
_LIST_PREPARERS = tuple(email for email in PREPARER_EMAILS if email != "brallan.leon@quick.us")
_STATUS_SUMMARY = QUOTE_STATUSES + (PRICE_PENDING_STATUS,)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_STATE_RE = re.compile(r"^[A-Z]{2}$")
_SQL_PATHS = (
    Path(__file__).resolve().parents[1] / "scripts" / "083_public_freight_quotes.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "091_public_freight_quotes_customer_contact.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "092_public_quote_ports.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "094_public_freight_quotes_local_pricing.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "095_public_freight_quotes_preparer_status.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "096_public_quote_locations_us_zips.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "097_public_freight_quotes_drayage_side_audit.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "098_public_freight_quotes_drayage_optional_weight.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "100_public_freight_quotes_drayage_price_pending.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "107_public_freight_quotes_service_number.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "110_public_freight_quotes_email_subject.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "111_freight_quote_notification_settings.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "116_public_freight_quotes_client_submission.sql",
)

_schema_ready = False
_schema_lock = threading.Lock()


class PublicQuoteValidationError(ValueError):
    """The public quote payload cannot be stored."""


class PublicQuoteNotFoundError(LookupError):
    """The quote number is not in public_freight_quotes."""


@dataclass(frozen=True)
class PublicQuoteInput:
    issued_at: datetime
    client_company_name: str
    client_email: str
    client_phone: str | None
    preparer_email: str
    customer_not_in_catalog: bool
    assigned_bdm: str | None
    origin_state: str
    origin_city: str
    origin_zip: str
    destination_state: str
    destination_city: str
    destination_zip: str
    origin_country: str | None
    origin_location_name: str | None
    origin_address: str | None
    destination_country: str | None
    destination_location_name: str | None
    destination_address: str | None
    drayage_port_side: str | None
    service_type: str
    equipment_type: str
    rate_type: str | None
    commodity: str | None
    weight_lb: Decimal | None
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None
    cost_amount: Decimal | None
    sale_amount: Decimal | None
    quote_status: str
    service_number: str | None = None
    price_confirmed: bool | None = None
    email_subject: str | None = None
    client_submitted: bool = False


@dataclass(frozen=True)
class NormalizedPublicQuote:
    issued_at: datetime
    valid_until: datetime
    client_company_name: str
    client_email: str
    client_phone: str | None
    preparer_email: str
    customer_not_in_catalog: bool
    assigned_bdm: str | None
    origin_state: str
    origin_city: str
    origin_zip: str
    destination_state: str
    destination_city: str
    destination_zip: str
    origin_country: str | None
    origin_location_name: str | None
    origin_address: str | None
    destination_country: str | None
    destination_location_name: str | None
    destination_address: str | None
    drayage_port_side: str | None
    service_type: str
    equipment_type: str
    rate_type: str | None
    commodity: str | None
    weight_lb: Decimal | None
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None
    cost_amount: Decimal | None
    sale_amount: Decimal | None
    quote_status: str
    service_number: str | None = None
    price_confirmed: bool | None = None
    email_subject: str | None = None
    client_submitted: bool = False


@dataclass(frozen=True)
class StoredPublicQuote:
    quote_number: str
    issued_at: datetime
    valid_until: datetime


def format_quote_number(sequence: int, issued_at: datetime) -> str:
    """Build ``QCT-YYYYMMDD-#####`` using the customer's local issue date."""
    if sequence < 1:
        raise PublicQuoteValidationError("Quote sequence is invalid.")
    return f"QCT-{issued_at.strftime('%Y%m%d')}-{sequence:05d}"


def normalize_public_quote(payload: PublicQuoteInput, *, now: datetime) -> NormalizedPublicQuote:
    """Validate a quote and set validity to 72 hours after the issue time."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise RuntimeError("now must be timezone-aware")

    issued_at = _aware_issue_time(payload.issued_at, now=now)
    length_in, width_in, height_in = _dimensions(
        payload.equipment_type,
        payload.length_in,
        payload.width_in,
        payload.height_in,
    )
    special = _optional_text(payload.special_requirements, field="Special requirements", max_len=2000)
    service_type = _choice(payload.service_type, SERVICE_TYPES, field="Service type")
    weight_lb = _weight(payload.weight_lb, required=service_type != "Drayage")
    client_submitted = bool(payload.client_submitted)
    if client_submitted:
        sale_amount, quote_status, price_confirmed = None, "Quoted", None
        cost_amount = None
    else:
        sale_amount, quote_status, price_confirmed = _confirmed_price(service_type, payload)
        cost_amount = _money(
            payload.cost_amount,
            field="Cost",
            required=service_type != "Local" and price_confirmed is not False,
        )
    service_number = _service_number(payload.service_number, quote_status=quote_status)
    email_subject = _optional_text(payload.email_subject, field="Subject", max_len=180)

    quote = NormalizedPublicQuote(
        issued_at=issued_at,
        valid_until=issued_at + QUOTE_VALIDITY,
        client_company_name=_clean_text(
            payload.client_company_name, field="Company name", min_len=2, max_len=160
        ),
        client_email=_clean_email(payload.client_email, field="Customer email"),
        client_phone=_optional_phone(payload.client_phone, field="Customer phone"),
        preparer_email=(
            _clean_email(payload.preparer_email, field="Your email")
            if client_submitted
            else _preparer_email(payload.preparer_email)
        ),
        customer_not_in_catalog=True if client_submitted else bool(payload.customer_not_in_catalog),
        assigned_bdm=(
            None
            if client_submitted
            else _assigned_bdm(
                payload.assigned_bdm,
                required=bool(payload.customer_not_in_catalog),
            )
        ),
        origin_state=_clean_state(payload.origin_state, field="Origin state"),
        origin_city=_clean_text(payload.origin_city, field="Origin city", min_len=1, max_len=80),
        origin_zip=_clean_zip(payload.origin_zip, field="Origin ZIP"),
        destination_state=_clean_state(payload.destination_state, field="Destination state"),
        destination_city=_clean_text(
            payload.destination_city, field="Destination city", min_len=1, max_len=80
        ),
        destination_zip=_clean_zip(payload.destination_zip, field="Destination ZIP"),
        origin_country=_place_detail(payload.origin_country, field="Pickup country", max_len=40),
        origin_location_name=_place_detail(payload.origin_location_name, field="Pickup name", max_len=80),
        origin_address=_place_detail(payload.origin_address, field="Pickup address", max_len=200),
        destination_country=_place_detail(payload.destination_country, field="Delivery country", max_len=40),
        destination_location_name=_place_detail(
            payload.destination_location_name, field="Delivery name", max_len=80
        ),
        destination_address=_place_detail(payload.destination_address, field="Delivery address", max_len=200),
        drayage_port_side=_port_side(service_type, payload.drayage_port_side),
        service_type=service_type,
        equipment_type=_equipment(payload.service_type, payload.equipment_type),
        rate_type=_rate_type(payload.service_type, payload.rate_type),
        commodity=_commodity(payload.service_type, payload.commodity),
        weight_lb=weight_lb,
        length_in=length_in,
        width_in=width_in,
        height_in=height_in,
        packaging_type=_choice(payload.packaging_type, PACKAGING_TYPES, field="Packaging"),
        packaging_quantity=_quantity(payload.packaging_quantity),
        special_requirements=special,
        cost_amount=cost_amount,
        sale_amount=sale_amount,
        quote_status=quote_status,
        service_number=service_number,
        price_confirmed=price_confirmed,
        email_subject=email_subject,
        client_submitted=client_submitted,
    )
    if quote.service_type == "Drayage" and quote.drayage_port_side == "pickup":
        quote = replace(
            quote,
            destination_country=_canonical_country(
                quote.destination_state, quote.destination_country, field="Delivery country"
            ),
        )
    elif quote.service_type == "Drayage" and quote.drayage_port_side == "delivery":
        quote = replace(
            quote,
            origin_country=_canonical_country(quote.origin_state, quote.origin_country, field="Pickup country"),
        )
    _validate_place_mode(quote)
    return quote


def ensure_public_freight_quote_schema() -> None:
    """Create quote tables and seed enabled locations once per process."""
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if _schema_ready:
            return
        _apply_schema()
        _ensure_us_zip_catalog()
        _schema_ready = True


def list_enabled_states() -> list[dict[str, str]]:
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT state_code, MIN(state_name) AS state_name
        FROM public_quote_locations
        WHERE enabled
        GROUP BY state_code
        ORDER BY MIN(state_name), state_code
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return [{"code": row["state_code"], "name": row["state_name"]} for row in rows]


def list_enabled_cities(state_code: str) -> list[str]:
    state = _clean_state(state_code, field="State")
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT DISTINCT city
        FROM public_quote_locations
        WHERE enabled AND state_code = :state_code
        ORDER BY city
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"state_code": state}).scalars().all()
    return list(rows)


def list_enabled_zips(state_code: str, city: str) -> list[str]:
    state = _clean_state(state_code, field="State")
    city_name = _clean_text(city, field="City", min_len=1, max_len=80)
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT DISTINCT zip_code
        FROM public_quote_locations
        WHERE enabled AND state_code = :state_code AND city = :city
        ORDER BY zip_code
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"state_code": state, "city": city_name}).scalars().all()
    return list(rows)


def list_locations_by_zip(zip_prefix: str, *, state_code: str | None = None) -> list[dict[str, str]]:
    """Enabled lanes whose ZIP starts with the typed prefix."""
    prefix = _zip_prefix(zip_prefix)
    if len(prefix) < 2:
        return []
    state = _clean_state(state_code, field="State") if state_code else None
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT state_code, MIN(state_name) AS state_name, city, zip_code
        FROM public_quote_locations
        WHERE enabled
          AND zip_code LIKE :prefix || '%'
          AND (:state_code IS NULL OR state_code = :state_code)
        GROUP BY state_code, city, zip_code
        ORDER BY zip_code, city
        LIMIT 100
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"prefix": prefix, "state_code": state}).mappings().all()
    return [
        {
            "state_code": row["state_code"],
            "state_name": row["state_name"],
            "city": row["city"],
            "zip_code": row["zip_code"],
        }
        for row in rows
    ]


def search_cities(query: str, *, state_code: str | None = None) -> list[dict[str, str | int]]:
    """Cities matching a name, optionally inside one state, with their ZIP count."""
    term = " ".join((query or "").split())
    if len(term) < 2 or len(term) > 80:
        return []
    state = _clean_state(state_code, field="State") if state_code else None
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT city, state_code, MIN(state_name) AS state_name,
               COUNT(DISTINCT zip_code) AS zip_count,
               MIN(zip_code) AS zip_code
        FROM public_quote_locations
        WHERE enabled
          AND (:state_code IS NULL OR state_code = :state_code)
          AND city ILIKE :pattern ESCAPE '\\'
        GROUP BY city, state_code
        ORDER BY city, state_code
        LIMIT 30
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(
            sql,
            {"state_code": state, "pattern": _like_contains(term)},
        ).mappings().all()
    return [
        {
            "city": row["city"],
            "state_code": row["state_code"],
            "state_name": row["state_name"],
            "zip_count": int(row["zip_count"]),
            "zip_code": row["zip_code"],
        }
        for row in rows
    ]


def search_places(
    *,
    country: str | None = None,
    state_code: str | None = None,
    city: str | None = None,
    zip_prefix: str | None = None,
) -> list[dict[str, str]]:
    """Enabled lanes narrowed by country, state, city, or ZIP."""
    state = _clean_state(state_code, field="State") if (state_code or "").strip() else None
    city_term = " ".join((city or "").split())
    zip_term = _zip_prefix(zip_prefix or "")
    country_term = " ".join((country or "").split()).upper()
    if state is None and len(city_term) < 2 and len(zip_term) < 2:
        return []
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT state_code, MIN(state_name) AS state_name, city, zip_code
        FROM public_quote_locations
        WHERE enabled
          AND (:state_code IS NULL OR state_code = :state_code)
          AND (:city IS NULL OR city ILIKE :city ESCAPE '\\')
          AND (:zip_prefix IS NULL OR UPPER(zip_code) LIKE :zip_prefix ESCAPE '\\')
        GROUP BY state_code, city, zip_code
        ORDER BY zip_code, city
        LIMIT 40
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(
            sql,
            {
                "state_code": state,
                "city": _like_contains(city_term) if len(city_term) >= 2 else None,
                "zip_prefix": f"{_like_contains(zip_term)[1:]}" if len(zip_term) >= 2 else None,
            },
        ).mappings().all()
    places = []
    for row in rows:
        place_country = _country_for_state(row["state_code"])
        if country_term and place_country != country_term and country_term not in place_country:
            continue
        places.append(
            {
                "country": place_country,
                "state_code": row["state_code"],
                "state_name": row["state_name"],
                "city": row["city"],
                "zip_code": row["zip_code"],
            }
        )
    return places


def list_ports() -> list[dict[str, str]]:
    """Every drayage port, so pickup and delivery can start from any field."""
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT country, state_code, city, port_name, address, zip_code
        FROM public_quote_ports
        ORDER BY port_name, city, zip_code
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return [
        {
            "country": row["country"],
            "state_code": row["state_code"],
            "city": row["city"],
            "port_name": row["port_name"],
            "address": row["address"],
            "zip_code": row["zip_code"],
        }
        for row in rows
    ]


def list_ports_by_zip(zip_prefix: str) -> list[dict[str, str]]:
    """Port and ramp rows whose ZIP starts with what the user typed."""
    prefix = _zip_prefix(zip_prefix)
    if len(prefix) < 2:
        return []
    digits = "".join(character for character in prefix if character.isdigit())
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT country, state_code, city, port_name, address, zip_code
        FROM public_quote_ports
        WHERE zip_code ILIKE :prefix || '%'
           OR replace(zip_code, ' ', '') ILIKE :compact || '%'
           OR (
                zip_code ~ '^[0-9]+$'
                AND :digits <> ''
                AND ltrim(zip_code, '0') ILIKE :digits || '%'
           )
        ORDER BY zip_code, port_name
        LIMIT 20
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(
            sql,
            {"prefix": prefix, "compact": prefix.replace(" ", ""), "digits": digits},
        ).mappings().all()
    return [
        {
            "country": row["country"],
            "state_code": row["state_code"],
            "city": row["city"],
            "port_name": row["port_name"],
            "address": row["address"],
            "zip_code": row["zip_code"],
        }
        for row in rows
    ]


def search_quote_customers(query: str) -> list[dict[str, str]]:
    """Match customer_quickbooks.name_customer as the user types."""
    term = " ".join((query or "").split())
    if len(term) < 2 or len(term) > 80:
        return []
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT name_customer, COALESCE(assigned_bdm, '') AS assigned_bdm
        FROM customer_quickbooks
        WHERE name_customer ILIKE :pattern ESCAPE '\\'
        ORDER BY name_customer
        LIMIT 20
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"pattern": _like_contains(term)}).mappings().all()
    return [
        {"name_customer": row["name_customer"], "assigned_bdm": row["assigned_bdm"]}
        for row in rows
    ]


def list_commercial_bdms() -> list[str]:
    """Unique commercial names from customer_quickbooks.assigned_bdm."""
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT DISTINCT btrim(assigned_bdm) AS assigned_bdm
        FROM customer_quickbooks
        WHERE btrim(COALESCE(assigned_bdm, '')) <> ''
        ORDER BY 1
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql).scalars().all()
    return sorted({name for name in (_commercial_bdm_name(row) for row in rows) if name})


def create_public_freight_quote(
    payload: PublicQuoteInput,
    *,
    source_ip: str | None,
    now: datetime | None = None,
) -> StoredPublicQuote:
    """Validate, confirm the lane is enabled, and store the quote."""
    current = now or datetime.now(timezone.utc)
    quote = normalize_public_quote(payload, now=current)
    ensure_public_freight_quote_schema()

    insert_sql = text(
        """
        INSERT INTO public_freight_quotes (
            quote_number, issued_at, valid_until,
            client_company_name, client_email, preparer_email, client_phone,
            customer_not_in_catalog, assigned_bdm,
            origin_state, origin_city, origin_zip,
            origin_country, origin_location_name, origin_address,
            destination_state, destination_city, destination_zip,
            destination_country, destination_location_name, destination_address,
            drayage_port_side,
            service_type, equipment_type, rate_type, commodity, weight_lb,
            length_in, width_in, height_in,
            packaging_type, packaging_quantity, special_requirements,
            cost_amount, sale_amount, quote_status, service_number, price_confirmed, email_subject,
            client_submitted, source_ip
        ) VALUES (
            :quote_number, :issued_at, :valid_until,
            :client_company_name, :client_email, :preparer_email, :client_phone,
            :customer_not_in_catalog, :assigned_bdm,
            :origin_state, :origin_city, :origin_zip,
            :origin_country, :origin_location_name, :origin_address,
            :destination_state, :destination_city, :destination_zip,
            :destination_country, :destination_location_name, :destination_address,
            :drayage_port_side,
            :service_type, :equipment_type, :rate_type, :commodity, :weight_lb,
            :length_in, :width_in, :height_in,
            :packaging_type, :packaging_quantity, :special_requirements,
            :cost_amount, :sale_amount, :quote_status, :service_number, :price_confirmed, :email_subject,
            :client_submitted, :source_ip
        )
        RETURNING quote_number, issued_at, valid_until
        """
    )

    with engine.begin() as conn:
        quote = _checked_quote(conn, quote)
        sequence = conn.execute(text("SELECT nextval('public_freight_quote_number_seq')")).scalar_one()
        quote_number = format_quote_number(int(sequence), quote.issued_at)
        row = conn.execute(
            insert_sql,
            {
                "quote_number": quote_number,
                "issued_at": quote.issued_at,
                "valid_until": quote.valid_until,
                "client_company_name": quote.client_company_name,
                "client_email": quote.client_email,
                "preparer_email": quote.preparer_email,
                "client_phone": quote.client_phone,
                "customer_not_in_catalog": quote.customer_not_in_catalog,
                "assigned_bdm": quote.assigned_bdm,
                "origin_state": quote.origin_state,
                "origin_city": quote.origin_city,
                "origin_zip": quote.origin_zip,
                "origin_country": quote.origin_country,
                "origin_location_name": quote.origin_location_name,
                "origin_address": quote.origin_address,
                "destination_state": quote.destination_state,
                "destination_city": quote.destination_city,
                "destination_zip": quote.destination_zip,
                "destination_country": quote.destination_country,
                "destination_location_name": quote.destination_location_name,
                "destination_address": quote.destination_address,
                "drayage_port_side": quote.drayage_port_side,
                "service_type": quote.service_type,
                "equipment_type": quote.equipment_type,
                "rate_type": quote.rate_type,
                "commodity": quote.commodity,
                "weight_lb": quote.weight_lb,
                "length_in": quote.length_in,
                "width_in": quote.width_in,
                "height_in": quote.height_in,
                "packaging_type": quote.packaging_type,
                "packaging_quantity": quote.packaging_quantity,
                "special_requirements": quote.special_requirements,
                "cost_amount": quote.cost_amount,
                "sale_amount": quote.sale_amount,
                "quote_status": quote.quote_status,
                "service_number": quote.service_number,
                "price_confirmed": quote.price_confirmed,
                "email_subject": quote.email_subject,
                "client_submitted": quote.client_submitted,
                "source_ip": (source_ip or "").strip() or None,
            },
        ).mappings().one()

    logger.info("public freight quote stored quote_number=%s", row["quote_number"])
    stored = StoredPublicQuote(
        quote_number=row["quote_number"],
        issued_at=row["issued_at"],
        valid_until=row["valid_until"],
    )
    _notify_quote_created(quote, stored)
    return stored


def _notify_quote_created(quote: NormalizedPublicQuote, stored: StoredPublicQuote) -> None:
    try:
        from services.freight_quote_email import notify_freight_quote_created

        notify_freight_quote_created(quote, stored)
    except Exception:
        logger.exception("Freight quote %s was stored but the notice could not be sent", stored.quote_number)


_QUOTE_NUMBER_RE = re.compile(r"^QCT-\d{8}-\d{5}$")
_QUOTE_LIST_ZONE = "America/New_York"


def freight_quote_list_filters(
    *,
    year: int,
    month: int,
    preparer_email: str | None,
    service_type: str | None,
) -> tuple[int, int, str | None, str | None]:
    """Validate the Transport quotes table filters. Month is the issue month."""
    if year < 2020 or year > 2100:
        raise PublicQuoteValidationError("Select a valid year.")
    if month < 1 or month > 12:
        raise PublicQuoteValidationError("Select a valid month.")
    email = (preparer_email or "").strip().lower() or None
    if email and (not _EMAIL_RE.fullmatch(email) or len(email) > 254):
        raise PublicQuoteValidationError("User email is not valid.")
    service = (service_type or "").strip() or None
    if service and service not in SERVICE_TYPES:
        raise PublicQuoteValidationError("Business line is not a supported service.")
    return year, month, email, service


def _sale_amount(value: object) -> float:
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def freight_quote_is_open(status: str | None) -> bool:
    """Open = every status except Won, Lost, and Cancelled."""
    return str(status or "").strip() not in CLOSED_QUOTE_STATUSES


def _canonical_service_type(service: str) -> str | None:
    """Map legacy types onto the By Business Line set; hide Intermodal."""
    raw = str(service or "").strip()
    if not raw:
        return None
    if raw in _SERVICE_TYPES_HIDDEN and raw not in _SERVICE_TYPE_ALIASES:
        return None
    return _SERVICE_TYPE_ALIASES.get(raw, raw)


def freight_quote_month_summary(rows: list[dict[str, object]]) -> dict[str, object]:
    """Counts for one issue month, before the user and business-line filters."""
    services = {service: 0 for service in SERVICE_TYPES}
    service_sales = {service: 0.0 for service in SERVICE_TYPES}
    preparers = {email: 0 for email in _LIST_PREPARERS}
    statuses = {status: 0 for status in _STATUS_SUMMARY}
    total_sale = 0.0
    open_count = 0
    for row in rows:
        service = _canonical_service_type(str(row.get("service_type") or ""))
        sale = _sale_amount(row.get("sale_amount"))
        total_sale += sale
        if service:
            if service in services:
                services[service] = services[service] + 1
                service_sales[service] = service_sales[service] + sale
            elif service not in _SERVICE_TYPES_HIDDEN:
                services[service] = services.get(service, 0) + 1
                service_sales[service] = service_sales.get(service, 0.0) + sale
        email = str(row.get("preparer_email") or "").strip().lower()
        if email and email in preparers:
            preparers[email] = preparers.get(email, 0) + 1
        status = str(row.get("quote_status") or "")
        if status:
            statuses[status] = statuses.get(status, 0) + 1
        if freight_quote_is_open(status):
            open_count += 1

    def packed(counts: dict[str, int], order: tuple[str, ...]) -> list[dict[str, object]]:
        keys = list(order) + [key for key in counts if key not in order]
        return [{"key": key, "count": counts[key]} for key in keys]

    by_service = []
    service_keys = list(SERVICE_TYPES) + [
        key for key in services if key not in SERVICE_TYPES and key not in _SERVICE_TYPES_HIDDEN
    ]
    for key in service_keys:
        by_service.append(
            {
                "key": key,
                "count": services.get(key, 0),
                "sale": round(service_sales.get(key, 0.0), 2),
            }
        )

    from qct.modules.quotes.api import annotate_month_summary

    return annotate_month_summary(
        {
            "total": len(rows),
            "total_sale": round(total_sale, 2),
            "open": open_count,
            "by_service": by_service,
            "by_preparer": packed(preparers, _LIST_PREPARERS),
            "by_status": packed(statuses, _STATUS_SUMMARY),
        }
    )


def list_freight_quotes(
    *,
    year: int,
    month: int,
    preparer_email: str | None = None,
    service_type: str | None = None,
) -> dict[str, object]:
    """Quotes issued in one month, optionally narrowed by preparer and service."""
    year, month, email, service = freight_quote_list_filters(
        year=year,
        month=month,
        preparer_email=preparer_email,
        service_type=service_type,
    )
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT quote_number, issued_at, preparer_email, client_company_name, service_type,
               origin_city, origin_state, origin_location_name,
               destination_city, destination_state, destination_location_name,
               equipment_type, cost_amount, sale_amount, quote_status, service_number, email_subject
        FROM public_freight_quotes
        WHERE EXTRACT(YEAR FROM issued_at AT TIME ZONE :zone) = :year
          AND EXTRACT(MONTH FROM issued_at AT TIME ZONE :zone) = :month
        ORDER BY issued_at DESC, quote_number DESC
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"zone": _QUOTE_LIST_ZONE, "year": year, "month": month}).mappings().all()
    preparers = sorted({str(row["preparer_email"]).lower() for row in rows if row["preparer_email"]})
    summary = freight_quote_month_summary([dict(row) for row in rows])
    matched = [
        row
        for row in rows
        if (email is None or str(row["preparer_email"] or "").lower() == email)
        and (service is None or row["service_type"] == service)
    ]
    return {
        "year": year,
        "month": month,
        "preparers": sorted((set(_LIST_PREPARERS) | set(preparers)) - {"brallan.leon@quick.us"}),
        "services": list(SERVICE_TYPES),
        "summary": summary,
        "quotes": [_quote_list_item(row) for row in matched],
    }


def get_freight_quote(quote_number: str) -> dict[str, object]:
    number = _quote_number(quote_number)
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT quote_number, issued_at, valid_until,
               client_company_name, client_email, preparer_email, client_phone,
               customer_not_in_catalog, assigned_bdm,
               origin_state, origin_city, origin_zip,
               origin_country, origin_location_name, origin_address,
               destination_state, destination_city, destination_zip,
               destination_country, destination_location_name, destination_address,
               drayage_port_side, edited_at, edited_by,
               service_type, equipment_type, rate_type, commodity, weight_lb,
               length_in, width_in, height_in,
               packaging_type, packaging_quantity, special_requirements,
               cost_amount, sale_amount, quote_status, service_number, price_confirmed, email_subject
        FROM public_freight_quotes
        WHERE quote_number = :quote_number
        """
    )
    with engine.connect() as conn:
        row = conn.execute(sql, {"quote_number": number}).mappings().first()
    if row is None:
        raise PublicQuoteNotFoundError("Quote was not found.")
    return _quote_detail(row)


def update_public_freight_quote(
    quote_number: str,
    payload: PublicQuoteInput,
    *,
    edited_by: str,
) -> StoredPublicQuote:
    """Replace a stored quote. The number, issue time, and validity stay as first saved."""
    number = _quote_number(quote_number)
    ensure_public_freight_quote_schema()
    update_sql = text(
        """
        UPDATE public_freight_quotes SET
            client_company_name = :client_company_name,
            client_email = :client_email,
            preparer_email = :preparer_email,
            client_phone = :client_phone,
            customer_not_in_catalog = :customer_not_in_catalog,
            assigned_bdm = :assigned_bdm,
            origin_state = :origin_state,
            origin_city = :origin_city,
            origin_zip = :origin_zip,
            origin_country = :origin_country,
            origin_location_name = :origin_location_name,
            origin_address = :origin_address,
            destination_state = :destination_state,
            destination_city = :destination_city,
            destination_zip = :destination_zip,
            destination_country = :destination_country,
            destination_location_name = :destination_location_name,
            destination_address = :destination_address,
            drayage_port_side = :drayage_port_side,
            edited_at = NOW(),
            edited_by = :edited_by,
            service_type = :service_type,
            equipment_type = :equipment_type,
            rate_type = :rate_type,
            commodity = :commodity,
            weight_lb = :weight_lb,
            length_in = :length_in,
            width_in = :width_in,
            height_in = :height_in,
            packaging_type = :packaging_type,
            packaging_quantity = :packaging_quantity,
            special_requirements = :special_requirements,
            cost_amount = :cost_amount,
            sale_amount = :sale_amount,
            quote_status = :quote_status,
            service_number = :service_number,
            price_confirmed = :price_confirmed,
            email_subject = :email_subject,
            client_submitted = :client_submitted
        WHERE quote_number = :quote_number
        RETURNING quote_number, issued_at, valid_until
        """
    )
    with engine.begin() as conn:
        existing = conn.execute(
            text(
                """
                SELECT issued_at
                FROM public_freight_quotes
                WHERE quote_number = :quote_number
                """
            ),
            {"quote_number": number},
        ).mappings().first()
        if existing is None:
            raise PublicQuoteNotFoundError("Quote was not found.")
        issued_at = existing["issued_at"]
        quote = normalize_public_quote(replace(payload, issued_at=issued_at), now=issued_at)
        quote = _checked_quote(conn, quote)
        row = conn.execute(
            update_sql,
            {
                "quote_number": number,
                "client_company_name": quote.client_company_name,
                "client_email": quote.client_email,
                "preparer_email": quote.preparer_email,
                "client_phone": quote.client_phone,
                "customer_not_in_catalog": quote.customer_not_in_catalog,
                "assigned_bdm": quote.assigned_bdm,
                "origin_state": quote.origin_state,
                "origin_city": quote.origin_city,
                "origin_zip": quote.origin_zip,
                "origin_country": quote.origin_country,
                "origin_location_name": quote.origin_location_name,
                "origin_address": quote.origin_address,
                "destination_state": quote.destination_state,
                "destination_city": quote.destination_city,
                "destination_zip": quote.destination_zip,
                "destination_country": quote.destination_country,
                "destination_location_name": quote.destination_location_name,
                "destination_address": quote.destination_address,
                "drayage_port_side": quote.drayage_port_side,
                "edited_by": edited_by.strip(),
                "service_type": quote.service_type,
                "equipment_type": quote.equipment_type,
                "rate_type": quote.rate_type,
                "commodity": quote.commodity,
                "weight_lb": quote.weight_lb,
                "length_in": quote.length_in,
                "width_in": quote.width_in,
                "height_in": quote.height_in,
                "packaging_type": quote.packaging_type,
                "packaging_quantity": quote.packaging_quantity,
                "special_requirements": quote.special_requirements,
                "cost_amount": quote.cost_amount,
                "sale_amount": quote.sale_amount,
                "quote_status": quote.quote_status,
                "service_number": quote.service_number,
                "price_confirmed": quote.price_confirmed,
                "email_subject": quote.email_subject,
                "client_submitted": quote.client_submitted,
            },
        ).mappings().one()
    logger.info("public freight quote updated quote_number=%s", number)
    return StoredPublicQuote(
        quote_number=row["quote_number"],
        issued_at=row["issued_at"],
        valid_until=row["valid_until"],
    )


def _checked_quote(conn, quote: NormalizedPublicQuote) -> NormalizedPublicQuote:
    if quote.client_submitted:
        quote = replace(quote, customer_not_in_catalog=True, assigned_bdm=None)
    elif quote.customer_not_in_catalog:
        allowed = set(list_commercial_bdms())
        if quote.assigned_bdm not in allowed:
            raise PublicQuoteValidationError("Select a commercial BDM.")
    else:
        catalog = _find_catalog_customer(conn, quote.client_company_name)
        if catalog is None:
            raise PublicQuoteValidationError("Select a customer from the list, or mark the customer as not listed.")
        quote = replace(
            quote,
            client_company_name=catalog["name_customer"],
            assigned_bdm=catalog["assigned_bdm"] or None,
        )
    if quote.service_type == "Drayage":
        if quote.drayage_port_side == "pickup":
            _require_port(
                conn,
                country=quote.origin_country or "",
                state_code=quote.origin_state,
                city=quote.origin_city,
                port_name=quote.origin_location_name or "",
                address=quote.origin_address or "",
                zip_code=quote.origin_zip,
                label="Pickup",
            )
            _require_enabled_location(
                conn,
                state_code=quote.destination_state,
                city=quote.destination_city,
                zip_code=quote.destination_zip,
                label="Delivery",
            )
        else:
            _require_port(
                conn,
                country=quote.destination_country or "",
                state_code=quote.destination_state,
                city=quote.destination_city,
                port_name=quote.destination_location_name or "",
                address=quote.destination_address or "",
                zip_code=quote.destination_zip,
                label="Delivery",
            )
            _require_enabled_location(
                conn,
                state_code=quote.origin_state,
                city=quote.origin_city,
                zip_code=quote.origin_zip,
                label="Pickup",
            )
        return quote
    _require_enabled_location(
        conn,
        state_code=quote.origin_state,
        city=quote.origin_city,
        zip_code=quote.origin_zip,
        label="Origin",
    )
    _require_enabled_location(
        conn,
        state_code=quote.destination_state,
        city=quote.destination_city,
        zip_code=quote.destination_zip,
        label="Destination",
    )
    return quote


def _quote_number(value: str) -> str:
    cleaned = (value or "").strip().upper()
    if not _QUOTE_NUMBER_RE.fullmatch(cleaned):
        raise PublicQuoteValidationError("Quote number is not valid.")
    return cleaned


def _money_text(value: object) -> str | None:
    if value is None:
        return None
    return f"{Decimal(str(value)):.2f}"


def _place_label(city: str, state: str, name: str | None) -> str:
    place = f"{city}, {state}"
    cleaned = (name or "").strip()
    return f"{cleaned} · {place}" if cleaned else place


def _quote_list_item(row) -> dict[str, object]:
    return {
        "quote_number": row["quote_number"],
        "issued_at": row["issued_at"],
        "preparer_email": row["preparer_email"],
        "client_company_name": row["client_company_name"],
        "service_type": row["service_type"],
        "origin": _place_label(row["origin_city"], row["origin_state"], row["origin_location_name"]),
        "destination": _place_label(
            row["destination_city"], row["destination_state"], row["destination_location_name"]
        ),
        "equipment_type": row["equipment_type"],
        "cost_amount": _money_text(row["cost_amount"]),
        "sale_amount": _money_text(row["sale_amount"]),
        "quote_status": row["quote_status"],
        "service_number": row["service_number"],
        "email_subject": row["email_subject"],
    }


def _quote_detail(row) -> dict[str, object]:
    return {
        "quote_number": row["quote_number"],
        "issued_at": row["issued_at"],
        "valid_until": row["valid_until"],
        "client_company_name": row["client_company_name"],
        "client_email": row["client_email"],
        "preparer_email": row["preparer_email"],
        "client_phone": row["client_phone"],
        "customer_not_in_catalog": bool(row["customer_not_in_catalog"]),
        "assigned_bdm": row["assigned_bdm"],
        "origin_state": row["origin_state"],
        "origin_city": row["origin_city"],
        "origin_zip": row["origin_zip"],
        "origin_country": row["origin_country"],
        "origin_location_name": row["origin_location_name"],
        "origin_address": row["origin_address"],
        "destination_state": row["destination_state"],
        "destination_city": row["destination_city"],
        "destination_zip": row["destination_zip"],
        "destination_country": row["destination_country"],
        "destination_location_name": row["destination_location_name"],
        "destination_address": row["destination_address"],
        "drayage_port_side": row["drayage_port_side"],
        "edited_at": row["edited_at"],
        "edited_by": row["edited_by"],
        "service_type": row["service_type"],
        "equipment_type": row["equipment_type"],
        "rate_type": row["rate_type"],
        "commodity": row["commodity"],
        "weight_lb": _money_text(row["weight_lb"]),
        "length_in": _money_text(row["length_in"]),
        "width_in": _money_text(row["width_in"]),
        "height_in": _money_text(row["height_in"]),
        "packaging_type": row["packaging_type"],
        "packaging_quantity": row["packaging_quantity"],
        "special_requirements": row["special_requirements"],
        "cost_amount": _money_text(row["cost_amount"]),
        "sale_amount": _money_text(row["sale_amount"]),
        "quote_status": row["quote_status"],
        "service_number": row["service_number"],
        "price_confirmed": row["price_confirmed"],
        "email_subject": row["email_subject"],
    }


def _ensure_us_zip_catalog() -> None:
    """Insert every US ZIP once. Source: GeoNames postal codes (geonames.org)."""
    path = Path(__file__).resolve().parents[1] / "data" / "us_zip_codes.csv"
    if not path.is_file():
        raise RuntimeError(f"Missing US ZIP catalog: {path}")
    with path.open(encoding="utf-8", newline="") as handle:
        payload = [
            (row["state_code"], row["state_name"], row["city"], row["zip_code"])
            for row in csv.DictReader(handle)
        ]
    with engine.begin() as conn:
        ready = conn.execute(
            text("SELECT 1 FROM public_quote_catalog_meta WHERE catalog_name = 'us_zips'")
        ).first()
        if ready:
            return
        from psycopg2.extras import execute_values

        raw = conn.connection
        dbapi = getattr(raw, "driver_connection", raw)
        cursor = dbapi.cursor()
        execute_values(
            cursor,
            """
            INSERT INTO public_quote_locations (state_code, state_name, city, zip_code)
            VALUES %s
            ON CONFLICT (state_code, city, zip_code) DO NOTHING
            """,
            payload,
            page_size=5000,
        )
        conn.execute(text("INSERT INTO public_quote_catalog_meta (catalog_name) VALUES ('us_zips')"))
        logger.info("Loaded %s US ZIP codes into public_quote_locations", len(payload))


def _apply_schema() -> None:
    missing = [path for path in _SQL_PATHS if not path.is_file()]
    if missing:
        raise RuntimeError(f"Missing public quote migration: {missing[0]}")
    statements: list[str] = []
    for path in _SQL_PATHS:
        statements.extend(_sql_statements(path.read_text(encoding="utf-8")))
    with engine.begin() as conn:
        primus_ready = conn.execute(text("SELECT to_regclass('public.primus_shipments')")).scalar()
        for statement in statements:
            if "primus_shipments" in statement and not primus_ready:
                logger.warning("Skipped public quote location seed because primus_shipments is missing")
                continue
            conn.execute(text(statement))


def _sql_statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


def _require_enabled_location(conn, *, state_code: str, city: str, zip_code: str, label: str) -> None:
    found = conn.execute(
        text(
            """
            SELECT 1
            FROM public_quote_locations
            WHERE enabled
              AND state_code = :state_code
              AND city = :city
              AND UPPER(TRIM(zip_code)) = :zip_code
            """
        ),
        {"state_code": state_code, "city": city, "zip_code": zip_code},
    ).first()
    if found is None:
        raise PublicQuoteValidationError(
            f"{label} is not an enabled location. Choose a ZIP from the list."
        )


def _require_port(
    conn,
    *,
    country: str,
    state_code: str,
    city: str,
    port_name: str,
    address: str,
    zip_code: str,
    label: str,
) -> None:
    found = conn.execute(
        text(
            """
            SELECT 1
            FROM public_quote_ports
            WHERE country = :country
              AND state_code = :state_code
              AND city = :city
              AND port_name = :port_name
              AND address = :address
              AND zip_code = :zip_code
            """
        ),
        {
            "country": country,
            "state_code": state_code,
            "city": city,
            "port_name": port_name,
            "address": address,
            "zip_code": zip_code,
        },
    ).first()
    if found is None:
        raise PublicQuoteValidationError(f"{label} is not a listed port. Choose a ZIP from the list.")


def _aware_issue_time(value: datetime, *, now: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise PublicQuoteValidationError("Issue time must include a time zone.")
    current = now.astimezone(timezone.utc)
    issued = value.astimezone(timezone.utc)
    if abs(issued - current) > ISSUED_AT_TOLERANCE:
        raise PublicQuoteValidationError(
            "Issue time must match the current time on your device. Refresh the page and submit again."
        )
    return value


def _clean_text(value: str, *, field: str, min_len: int, max_len: int) -> str:
    cleaned = " ".join((value or "").split())
    if len(cleaned) < min_len or len(cleaned) > max_len:
        raise PublicQuoteValidationError(f"{field} must be between {min_len} and {max_len} characters.")
    return cleaned


def _optional_text(value: str | None, *, field: str, max_len: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise PublicQuoteValidationError(f"{field} must be {max_len} characters or fewer.")
    return cleaned


def _clean_email(value: str, *, field: str) -> str:
    cleaned = (value or "").strip().lower()
    if not _EMAIL_RE.fullmatch(cleaned) or len(cleaned) > 254:
        raise PublicQuoteValidationError(f"{field} must be a valid email address.")
    return cleaned


def _optional_phone(value: str | None, *, field: str) -> str | None:
    cleaned = " ".join((value or "").split())
    if not cleaned:
        return None
    return _clean_phone(cleaned, field=field)


def _assigned_bdm(value: str | None, *, required: bool) -> str | None:
    cleaned = _commercial_bdm_name(value or "")
    if required and not cleaned:
        raise PublicQuoteValidationError("Select a commercial BDM.")
    if not required:
        return cleaned or None
    return cleaned


def _commercial_bdm_name(value: str) -> str:
    cleaned = " ".join((value or "").split()).upper()
    if not cleaned or cleaned in NON_COMMERCIAL_ASSIGNED_BDM:
        return ""
    parts = cleaned.split(" ")
    if len(parts) < 2:
        return ""
    if any(not part.replace("-", "").isalpha() for part in parts):
        return ""
    return cleaned


def _like_contains(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _zip_prefix(value: str) -> str:
    return "".join(character for character in (value or "").upper() if character.isalnum())[:12]


def _find_catalog_customer(conn, company_name: str) -> dict[str, str] | None:
    row = conn.execute(
        text(
            """
            SELECT name_customer, btrim(COALESCE(assigned_bdm, '')) AS assigned_bdm
            FROM customer_quickbooks
            WHERE upper(btrim(name_customer)) = upper(btrim(:name))
            ORDER BY name_customer
            LIMIT 1
            """
        ),
        {"name": company_name},
    ).mappings().first()
    if row is None:
        return None
    return {"name_customer": row["name_customer"], "assigned_bdm": row["assigned_bdm"]}


def _preparer_email(value: str) -> str:
    cleaned = _clean_email(value, field="Your email")
    if cleaned not in PREPARER_EMAILS:
        raise PublicQuoteValidationError("Your email is not a supported option.")
    return cleaned


def _clean_phone(value: str, *, field: str) -> str:
    cleaned = " ".join((value or "").split())
    digits = sum(character.isdigit() for character in cleaned)
    if digits < 7 or digits > 15 or not re.fullmatch(r"[0-9+().\-\s]+", cleaned):
        raise PublicQuoteValidationError(f"{field} must be a valid phone number.")
    return cleaned


def _clean_state(value: str, *, field: str) -> str:
    cleaned = (value or "").strip().upper()
    if not _STATE_RE.fullmatch(cleaned):
        raise PublicQuoteValidationError(f"{field} must be a 2-letter code.")
    return cleaned


def _clean_zip(value: str, *, field: str) -> str:
    cleaned = " ".join((value or "").split()).upper()
    if len(cleaned) < 3 or len(cleaned) > 12:
        raise PublicQuoteValidationError(f"{field} is not valid.")
    return cleaned


def _equipment(service: str, equipment: str) -> str:
    service_name = _choice(service, SERVICE_TYPES, field="Service type")
    if service_name == "Drayage":
        return _choice(equipment, DRAYAGE_EQUIPMENT, field="Equipment type")
    if service_name == "Local":
        return _choice(equipment, LOCAL_EQUIPMENT, field="Equipment type")
    return _choice(equipment, EQUIPMENT_TYPES, field="Equipment type")


def _rate_type(service: str, value: str | None) -> str | None:
    service_name = _choice(service, SERVICE_TYPES, field="Service type")
    cleaned = (value or "").strip()
    if service_name != "Local":
        if cleaned:
            raise PublicQuoteValidationError("Rate type is only used for Local.")
        return None
    return _choice(cleaned, LOCAL_RATE_TYPES, field="Rate type")


def _commodity(service: str, value: str | None) -> str | None:
    service_name = _choice(service, SERVICE_TYPES, field="Service type")
    if service_name != "Drayage":
        allowed = LOCAL_COMMODITIES if service_name == "Local" else COMMODITIES
        return _choice(value or "", allowed, field="Commodity")
    cleaned = " ".join((value or "").replace(";", ",").split())
    if not cleaned:
        return None
    selected: list[str] = []
    for part in cleaned.split(","):
        token = part.strip()
        if token not in DRAYAGE_FLAGS:
            raise PublicQuoteValidationError("Commodity is not a supported Drayage option.")
        if token not in selected:
            selected.append(token)
    return ", ".join(flag for flag in DRAYAGE_FLAGS if flag in selected)


def _place_detail(value: str | None, *, field: str, max_len: int) -> str | None:
    return _optional_text(value, field=field, max_len=max_len)


def _country_for_state(state_code: str) -> str:
    if state_code in _CA_PROVINCES:
        return "CANADA"
    return "UNITED STATES"


def _canonical_country(state_code: str, value: str | None, *, field: str) -> str:
    expected = _country_for_state(state_code)
    cleaned = " ".join((value or "").split()).upper()
    aliases = (
        {"UNITED STATES", "UNITED STATES OF AMERICA", "USA", "US"}
        if expected == "UNITED STATES"
        else {"CANADA", "CA"}
    )
    if cleaned not in aliases:
        raise PublicQuoteValidationError(f"{field} does not match the state.")
    return expected


def _validate_place_mode(quote: NormalizedPublicQuote) -> None:
    details = (
        quote.origin_country,
        quote.origin_location_name,
        quote.origin_address,
        quote.destination_country,
        quote.destination_location_name,
        quote.destination_address,
    )
    if quote.service_type != "Drayage":
        if quote.drayage_port_side is not None or any(item is not None for item in details):
            raise PublicQuoteValidationError("Port details are only used for Drayage.")
        if quote.service_type == "Local" and (
            quote.origin_state != LOCAL_STATE or quote.destination_state != LOCAL_STATE
        ):
            raise PublicQuoteValidationError("Local pickup and delivery must be in Florida.")
        return
    if quote.drayage_port_side == "pickup":
        _require_port_text(quote.origin_country, quote.origin_location_name, quote.origin_address, label="pickup")
        _require_inland_text(
            quote.destination_country,
            quote.destination_location_name,
            quote.destination_address,
            label="delivery",
        )
        return
    _require_port_text(
        quote.destination_country,
        quote.destination_location_name,
        quote.destination_address,
        label="delivery",
    )
    _require_inland_text(quote.origin_country, quote.origin_location_name, quote.origin_address, label="pickup")


def _require_port_text(country: str | None, name: str | None, address: str | None, *, label: str) -> None:
    if not country or not name or not address:
        raise PublicQuoteValidationError(f"Select the {label} port.")


def _require_inland_text(country: str | None, name: str | None, address: str | None, *, label: str) -> None:
    if name:
        raise PublicQuoteValidationError(f"The {label} is not the port.")
    if not country or not address:
        raise PublicQuoteValidationError(f"Enter the {label} country and address.")


def _port_side(service: str, value: str | None) -> str | None:
    cleaned = (value or "").strip().lower()
    if service != "Drayage":
        if cleaned:
            raise PublicQuoteValidationError("Port side is only used for Drayage.")
        return None
    if cleaned not in PORT_SIDES:
        raise PublicQuoteValidationError("Select whether the port is pickup or delivery.")
    return cleaned


def _choice(value: str, allowed: tuple[str, ...], *, field: str) -> str:
    cleaned = (value or "").strip()
    if cleaned not in allowed:
        raise PublicQuoteValidationError(f"{field} is not a supported option.")
    return cleaned


def _quantity(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PublicQuoteValidationError("Packaging quantity must be a whole number.")
    if value < 1 or value > MAX_PACKAGING_QUANTITY:
        raise PublicQuoteValidationError("Packaging quantity must be between 1 and 99999.")
    return value


def _confirmed_price(
    service_type: str, payload: PublicQuoteInput
) -> tuple[Decimal | None, str, bool | None]:
    """Drayage without a price stays on Working On The Price until a sale value is stored."""
    if service_type != "Drayage":
        if payload.price_confirmed is not None:
            raise PublicQuoteValidationError("Price confirmation is only used for Drayage.")
        if payload.sale_amount is None:
            raise PublicQuoteValidationError("Sale value is required.")
        return (
            _positive_decimal(payload.sale_amount, field="Sale value", maximum=MAX_MONEY_USD, unit="USD"),
            _choice(payload.quote_status, QUOTE_STATUSES, field="Quote status"),
            None,
        )
    if payload.price_confirmed is None:
        raise PublicQuoteValidationError("Confirm whether the price is already available.")
    if not payload.price_confirmed:
        if payload.sale_amount is not None:
            raise PublicQuoteValidationError("Leave the sale value empty until the price is available.")
        return None, PRICE_PENDING_STATUS, False
    if payload.sale_amount is None:
        raise PublicQuoteValidationError("Sale value is required.")
    if payload.quote_status == PRICE_PENDING_STATUS:
        raise PublicQuoteValidationError("Select the quote status once the price is assigned.")
    return (
        _positive_decimal(payload.sale_amount, field="Sale value", maximum=MAX_MONEY_USD, unit="USD"),
        _choice(payload.quote_status, QUOTE_STATUSES, field="Quote status"),
        True,
    )


def _service_number(value: str | None, *, quote_status: str) -> str | None:
    cleaned = (value or "").strip()
    if quote_status == "Won":
        if not cleaned:
            raise PublicQuoteValidationError(
                "Service number is required when the quote is Won (Primus BOL or QuickApp service ID)."
            )
        if len(cleaned) > 80:
            raise PublicQuoteValidationError("Service number must be at most 80 characters.")
        return cleaned
    return cleaned or None


def _weight(value: Decimal | None, *, required: bool) -> Decimal | None:
    if value is None:
        if required:
            raise PublicQuoteValidationError("Total weight is required.")
        return None
    return _positive_decimal(value, field="Total weight", maximum=MAX_WEIGHT_LB, unit="lb")


def _money(value: Decimal | None, *, field: str, required: bool) -> Decimal | None:
    if value is None:
        if required:
            raise PublicQuoteValidationError(f"{field} is required.")
        return None
    return _positive_decimal(value, field=field, maximum=MAX_MONEY_USD, unit="USD")


def _positive_decimal(value: Decimal, *, field: str, maximum: Decimal, unit: str) -> Decimal:
    try:
        raw = Decimal(value)
        amount = raw.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise PublicQuoteValidationError(f"{field} must be a number.") from exc
    if raw != amount:
        raise PublicQuoteValidationError(f"{field} can have at most 2 decimal places.")
    if amount <= 0 or amount > maximum:
        raise PublicQuoteValidationError(f"{field} must be greater than 0 and at most {maximum} {unit}.")
    return amount


def _dimensions(
    _equipment_type: str,
    length_in: Decimal | None,
    width_in: Decimal | None,
    height_in: Decimal | None,
) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    if length_in is None and width_in is None and height_in is None:
        return None, None, None
    if length_in is None or width_in is None or height_in is None:
        raise PublicQuoteValidationError("Enter length, width, and height together, in inches.")
    return (
        _positive_decimal(length_in, field="Length", maximum=MAX_DIMENSION_IN, unit="in"),
        _positive_decimal(width_in, field="Width", maximum=MAX_DIMENSION_IN, unit="in"),
        _positive_decimal(height_in, field="Height", maximum=MAX_DIMENSION_IN, unit="in"),
    )
