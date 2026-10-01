"""Public freight quote registration.

Quotes are stored in ``usa_operation.public_freight_quotes``.
The quote number is assigned by the database sequence.
Validity is always 72 hours after the customer's issue timestamp.
Origin and destination options come from enabled rows in ``public_quote_locations``,
seeded from Primus shipper and consignee lanes.
"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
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
MAX_PACKAGING_QUANTITY = 99_999

SERVICE_TYPES = ("FTL", "LTL", "Intermodal", "Drayage", "PTL")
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
DIMENSIONS_REQUIRED_EQUIPMENT = frozenset({"Dry Van 53'", "Flatbed", "Step Deck"})
COMMODITIES = ("General Cargo", "Hazmat", "Reefer", "Product")
PACKAGING_TYPES = ("Pallet", "Boxes", "Skids", "Drums", "Crates")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_STATE_RE = re.compile(r"^[A-Z]{2}$")
_SQL_PATH = Path(__file__).resolve().parents[1] / "scripts" / "083_public_freight_quotes.sql"

_schema_ready = False
_schema_lock = threading.Lock()


class PublicQuoteValidationError(ValueError):
    """The public quote payload cannot be stored."""


@dataclass(frozen=True)
class PublicQuoteInput:
    issued_at: datetime
    client_company_name: str
    client_email: str
    client_phone: str
    executive_name: str
    executive_email: str
    executive_phone: str
    origin_state: str
    origin_city: str
    origin_zip: str
    destination_state: str
    destination_city: str
    destination_zip: str
    service_type: str
    equipment_type: str
    commodity: str
    weight_lb: Decimal
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None


@dataclass(frozen=True)
class NormalizedPublicQuote:
    issued_at: datetime
    valid_until: datetime
    client_company_name: str
    client_email: str
    client_phone: str
    executive_name: str
    executive_email: str
    executive_phone: str
    origin_state: str
    origin_city: str
    origin_zip: str
    destination_state: str
    destination_city: str
    destination_zip: str
    service_type: str
    equipment_type: str
    commodity: str
    weight_lb: Decimal
    length_in: Decimal | None
    width_in: Decimal | None
    height_in: Decimal | None
    packaging_type: str
    packaging_quantity: int
    special_requirements: str | None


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

    return NormalizedPublicQuote(
        issued_at=issued_at,
        valid_until=issued_at + QUOTE_VALIDITY,
        client_company_name=_clean_text(
            payload.client_company_name, field="Company name", min_len=2, max_len=160
        ),
        client_email=_clean_email(payload.client_email, field="Customer email"),
        client_phone=_clean_phone(payload.client_phone, field="Customer phone"),
        executive_name=_clean_text(
            payload.executive_name, field="Pricing contact name", min_len=2, max_len=120
        ),
        executive_email=_clean_email(payload.executive_email, field="Pricing contact email"),
        executive_phone=_clean_phone(payload.executive_phone, field="Pricing contact phone"),
        origin_state=_clean_state(payload.origin_state, field="Origin state"),
        origin_city=_clean_text(payload.origin_city, field="Origin city", min_len=1, max_len=80),
        origin_zip=_clean_zip(payload.origin_zip, field="Origin ZIP"),
        destination_state=_clean_state(payload.destination_state, field="Destination state"),
        destination_city=_clean_text(
            payload.destination_city, field="Destination city", min_len=1, max_len=80
        ),
        destination_zip=_clean_zip(payload.destination_zip, field="Destination ZIP"),
        service_type=_choice(payload.service_type, SERVICE_TYPES, field="Service type"),
        equipment_type=_choice(payload.equipment_type, EQUIPMENT_TYPES, field="Equipment type"),
        commodity=_choice(payload.commodity, COMMODITIES, field="Commodity"),
        weight_lb=weight_lb,
        length_in=length_in,
        width_in=width_in,
        height_in=height_in,
        packaging_type=_choice(payload.packaging_type, PACKAGING_TYPES, field="Packaging"),
        packaging_quantity=_quantity(payload.packaging_quantity),
        special_requirements=special,
    )


def ensure_public_freight_quote_schema() -> None:
    """Create quote tables and seed enabled locations once per process."""
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if _schema_ready:
            return
        _apply_schema()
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
            client_company_name, client_email, client_phone,
            executive_name, executive_email, executive_phone,
            origin_state, origin_city, origin_zip,
            destination_state, destination_city, destination_zip,
            service_type, equipment_type, commodity, weight_lb,
            length_in, width_in, height_in,
            packaging_type, packaging_quantity, special_requirements, source_ip
        ) VALUES (
            :quote_number, :issued_at, :valid_until,
            :client_company_name, :client_email, :client_phone,
            :executive_name, :executive_email, :executive_phone,
            :origin_state, :origin_city, :origin_zip,
            :destination_state, :destination_city, :destination_zip,
            :service_type, :equipment_type, :commodity, :weight_lb,
            :length_in, :width_in, :height_in,
            :packaging_type, :packaging_quantity, :special_requirements, :source_ip
        )
        RETURNING quote_number, issued_at, valid_until
        """
    )

    with engine.begin() as conn:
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
                "client_phone": quote.client_phone,
                "executive_name": quote.executive_name,
                "executive_email": quote.executive_email,
                "executive_phone": quote.executive_phone,
                "origin_state": quote.origin_state,
                "origin_city": quote.origin_city,
                "origin_zip": quote.origin_zip,
                "destination_state": quote.destination_state,
                "destination_city": quote.destination_city,
                "destination_zip": quote.destination_zip,
                "service_type": quote.service_type,
                "equipment_type": quote.equipment_type,
                "commodity": quote.commodity,
                "weight_lb": quote.weight_lb,
                "length_in": quote.length_in,
                "width_in": quote.width_in,
                "height_in": quote.height_in,
                "packaging_type": quote.packaging_type,
                "packaging_quantity": quote.packaging_quantity,
                "special_requirements": quote.special_requirements,
                "source_ip": (source_ip or "").strip() or None,
            },
        ).mappings().one()

    logger.info("public freight quote stored quote_number=%s", row["quote_number"])
    return StoredPublicQuote(
        quote_number=row["quote_number"],
        issued_at=row["issued_at"],
        valid_until=row["valid_until"],
    )


def _apply_schema() -> None:
    if not _SQL_PATH.is_file():
        raise RuntimeError(f"Missing public quote migration: {_SQL_PATH}")
    statements = _sql_statements(_SQL_PATH.read_text(encoding="utf-8"))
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
            f"{label} is not an enabled location. Choose the state, then the city, then the ZIP."
        )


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
    equipment_type: str,
    length_in: Decimal | None,
    width_in: Decimal | None,
    height_in: Decimal | None,
) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    equipment = _choice(equipment_type, EQUIPMENT_TYPES, field="Equipment type")
    if length_in is None and width_in is None and height_in is None:
        if equipment in DIMENSIONS_REQUIRED_EQUIPMENT:
            raise PublicQuoteValidationError(
                "Dimensions (L x W x H) are required for Dry Van 53', Flatbed, and Step Deck."
            )
        return None, None, None
    if length_in is None or width_in is None or height_in is None:
        raise PublicQuoteValidationError("Enter length, width, and height together, in inches.")
    return (
        _positive_decimal(length_in, field="Length", maximum=MAX_DIMENSION_IN, unit="in"),
        _positive_decimal(width_in, field="Width", maximum=MAX_DIMENSION_IN, unit="in"),
        _positive_decimal(height_in, field="Height", maximum=MAX_DIMENSION_IN, unit="in"),
    )
