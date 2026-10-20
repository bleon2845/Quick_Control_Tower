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

SERVICE_TYPES = ("FTL", "Local", "Intermodal", "Drayage", "PTL")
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
DRAYAGE_EQUIPMENT = ("Container 20'", "Container 40'", "HC", "Flat Rack", "OGG")
LOCAL_EQUIPMENT = ("Flatbed", "Trailer", "Truck 26", "Van")
LOCAL_RATE_TYPES = ("Dedicated / Distribution", "LTL", "Airport Transfer", "FTL")
DRAYAGE_FLAGS = ("Bonded", "Hazmat", "Reefer", "Overweight", "Residential", "Pre-pull", "Tri-axle")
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
LOCAL_STATE = "FL"
PREPARER_EMAILS = (
    "laura.aguirre@quick.us",
    "brallan.leon@quick.us",
    "juan.mesa@quick.us",
    "maria.ferrer@quick.us",
    "maribel.acosta@quick.us",
    "santiago.dossman@quick.us",
)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_STATE_RE = re.compile(r"^[A-Z]{2}$")
_SQL_PATHS = (
    Path(__file__).resolve().parents[1] / "scripts" / "083_public_freight_quotes.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "091_public_freight_quotes_customer_contact.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "092_public_quote_ports.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "094_public_freight_quotes_local_pricing.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "095_public_freight_quotes_preparer_status.sql",
    Path(__file__).resolve().parents[1] / "scripts" / "096_public_quote_locations_us_zips.sql",
)

_schema_ready = False
_schema_lock = threading.Lock()


class PublicQuoteValidationError(ValueError):
    """The public quote payload cannot be stored."""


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
    service_type: str
    equipment_type: str
    rate_type: str | None
    commodity: str | None
    weight_lb: Decimal
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None
    cost_amount: Decimal | None
    sale_amount: Decimal
    quote_status: str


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
    service_type: str
    equipment_type: str
    rate_type: str | None
    commodity: str | None
    weight_lb: Decimal
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None
    cost_amount: Decimal | None
    sale_amount: Decimal
    quote_status: str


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
    weight_lb = _positive_decimal(
        payload.weight_lb,
        field="Total weight",
        maximum=MAX_WEIGHT_LB,
        unit="lb",
    )
    length_in, width_in, height_in = _dimensions(
        payload.equipment_type,
        payload.length_in,
        payload.width_in,
        payload.height_in,
    )
    special = _optional_text(payload.special_requirements, field="Special requirements", max_len=2000)
    service_type = _choice(payload.service_type, SERVICE_TYPES, field="Service type")
    cost_amount = _money(payload.cost_amount, field="Cost", required=service_type != "Local")

    quote = NormalizedPublicQuote(
        issued_at=issued_at,
        valid_until=issued_at + QUOTE_VALIDITY,
        client_company_name=_clean_text(
            payload.client_company_name, field="Company name", min_len=2, max_len=160
        ),
        client_email=_clean_email(payload.client_email, field="Customer email"),
        client_phone=_optional_phone(payload.client_phone, field="Customer phone"),
        preparer_email=_preparer_email(payload.preparer_email),
        customer_not_in_catalog=bool(payload.customer_not_in_catalog),
        assigned_bdm=_assigned_bdm(
            payload.assigned_bdm,
            required=bool(payload.customer_not_in_catalog),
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
        origin_address=_place_detail(payload.origin_address, field="Pickup address", max_len=120),
        destination_country=_place_detail(payload.destination_country, field="Delivery country", max_len=40),
        destination_location_name=_place_detail(
            payload.destination_location_name, field="Delivery name", max_len=80
        ),
        destination_address=_place_detail(payload.destination_address, field="Delivery address", max_len=120),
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
        sale_amount=_positive_decimal(
            payload.sale_amount, field="Sale value", maximum=MAX_MONEY_USD, unit="USD"
        ),
        quote_status=_choice(payload.quote_status, QUOTE_STATUSES, field="Quote status"),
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
            service_type, equipment_type, rate_type, commodity, weight_lb,
            length_in, width_in, height_in,
            packaging_type, packaging_quantity, special_requirements,
            cost_amount, sale_amount, quote_status, source_ip
        ) VALUES (
            :quote_number, :issued_at, :valid_until,
            :client_company_name, :client_email, :preparer_email, :client_phone,
            :customer_not_in_catalog, :assigned_bdm,
            :origin_state, :origin_city, :origin_zip,
            :origin_country, :origin_location_name, :origin_address,
            :destination_state, :destination_city, :destination_zip,
            :destination_country, :destination_location_name, :destination_address,
            :service_type, :equipment_type, :rate_type, :commodity, :weight_lb,
            :length_in, :width_in, :height_in,
            :packaging_type, :packaging_quantity, :special_requirements,
            :cost_amount, :sale_amount, :quote_status, :source_ip
        )
        RETURNING quote_number, issued_at, valid_until
        """
    )

    with engine.begin() as conn:
        if quote.customer_not_in_catalog:
            allowed = set(list_commercial_bdms())
            if quote.assigned_bdm not in allowed:
                raise PublicQuoteValidationError("Select a commercial BDM.")
        else:
            catalog = _find_catalog_customer(conn, quote.client_company_name)
            if catalog is None:
                raise PublicQuoteValidationError(
                    "Select a customer from the list, or mark the customer as not listed."
                )
            quote = replace(
                quote,
                client_company_name=catalog["name_customer"],
                assigned_bdm=catalog["assigned_bdm"] or None,
            )
        if quote.service_type == "Drayage":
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
        else:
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
                "source_ip": (source_ip or "").strip() or None,
            },
        ).mappings().one()

    logger.info("public freight quote stored quote_number=%s", row["quote_number"])
    return StoredPublicQuote(
        quote_number=row["quote_number"],
        issued_at=row["issued_at"],
        valid_until=row["valid_until"],
    )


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
        return _choice(value or "", COMMODITIES, field="Commodity")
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


def _validate_place_mode(quote: NormalizedPublicQuote) -> None:
    details = (
        quote.origin_country,
        quote.origin_location_name,
        quote.origin_address,
        quote.destination_country,
        quote.destination_location_name,
        quote.destination_address,
    )
    if quote.service_type == "Drayage":
        if any(item is None for item in details):
            raise PublicQuoteValidationError("Select a port ZIP for pickup and delivery.")
        return
    if any(item is not None for item in details):
        raise PublicQuoteValidationError("Port details are only used for Drayage.")
    if quote.service_type == "Local" and (
        quote.origin_state != LOCAL_STATE or quote.destination_state != LOCAL_STATE
    ):
        raise PublicQuoteValidationError("Local pickup and delivery must be in Florida.")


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
