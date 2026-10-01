from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from services.public_freight_quotes import (
    PublicQuoteInput,
    PublicQuoteValidationError,
    format_quote_number,
    normalize_public_quote,
)

UTC = timezone.utc
EASTERN = timezone(timedelta(hours=-5))


def _quote(**overrides: object) -> PublicQuoteInput:
    payload: dict[str, object] = {
        "issued_at": datetime(2026, 10, 1, 16, 7, tzinfo=UTC),
        "client_company_name": "Acme Logistics",
        "client_email": "Ops@Acme.com",
        "client_phone": "305-555-0100",
        "executive_name": "Ana Perez",
        "executive_email": "ana@quick.us",
        "executive_phone": "+1 305 555 0199",
        "origin_state": "fl",
        "origin_city": "Miami",
        "origin_zip": "33101",
        "destination_state": "TX",
        "destination_city": "Dallas",
        "destination_zip": "75201",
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
    }
    payload.update(overrides)
    return PublicQuoteInput(**payload)  # type: ignore[arg-type]


def test_validity_is_72_hours_after_issue_time() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    quote = normalize_public_quote(_quote(issued_at=issued), now=issued)
    assert quote.valid_until == issued + timedelta(hours=72)
    assert quote.client_email == "ops@acme.com"
    assert quote.origin_state == "FL"
    assert quote.special_requirements == "Keep at 34 F"


def test_quote_number_uses_the_customer_local_date() -> None:
    issued = datetime(2026, 10, 1, 23, 30, tzinfo=EASTERN)
    assert format_quote_number(7, issued) == "QCT-20261001-00007"


def test_flatbed_step_deck_and_dry_van_require_dimensions() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    for equipment in ("Flatbed", "Step Deck", "Dry Van 53'"):
        with pytest.raises(PublicQuoteValidationError, match="Dimensions"):
            normalize_public_quote(
                _quote(equipment_type=equipment),
                now=issued,
            )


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


def test_weight_and_quantity_must_be_positive() -> None:
    issued = datetime(2026, 10, 1, 16, 7, tzinfo=UTC)
    with pytest.raises(PublicQuoteValidationError, match="weight"):
        normalize_public_quote(_quote(weight_lb=Decimal("0")), now=issued)
    with pytest.raises(PublicQuoteValidationError, match="quantity"):
        normalize_public_quote(_quote(packaging_quantity=0), now=issued)
