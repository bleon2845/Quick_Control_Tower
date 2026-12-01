"""The public client route accepts only a request and never stores internal fields."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from api.app import dependencies
from api.app.config import get_settings
from api.app.rate_limit import limiter
from api.app.routers import brokerage, public_quotes
from services.public_freight_quotes import PublicQuoteInput, normalize_public_quote

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)

REQUEST = {
    "client_company_name": "Example Company",
    "client_email": "person@example.com",
    "preparer_email": "buyer@example.com",
    "client_phone": "305-555-0100",
    "origin_state": "FL",
    "origin_city": "Miami",
    "origin_zip": "33101",
    "destination_state": "TX",
    "destination_city": "Dallas",
    "destination_zip": "75201",
    "service_type": "FTL",
    "equipment_type": "Dry Van 53'",
    "packaging_type": "Pallet",
    "packaging_quantity": 1,
    "weight_lb": "1000",
    "commodity": "General Cargo",
}

FORBIDDEN = (
    "issued_at",
    "customer_not_in_catalog",
    "assigned_bdm",
    "cost_amount",
    "sale_amount",
    "quote_status",
    "service_number",
    "price_confirmed",
    "email_subject",
    "client_submitted",
)

STAFF_QUOTE = {
    **REQUEST,
    "issued_at": NOW.isoformat(),
    "preparer_email": "laura.aguirre@quick.us",
    "customer_not_in_catalog": True,
    "assigned_bdm": "Example BDM",
    "cost_amount": "100.00",
    "sale_amount": "150.00",
    "quote_status": "Quoted",
}


@pytest.fixture
def saved(monkeypatch: pytest.MonkeyPatch) -> list[PublicQuoteInput]:
    captured: list[PublicQuoteInput] = []

    def create(payload: PublicQuoteInput, *, source_ip: str | None, now: datetime | None = None) -> SimpleNamespace:
        del source_ip, now
        captured.append(payload)
        return SimpleNamespace(quote_number="QCT-20261130-00009", issued_at=NOW, valid_until=NOW)

    monkeypatch.setattr("services.public_freight_quotes.create_public_freight_quote", create)
    monkeypatch.setattr("api.app.routers.public_quotes.create_public_freight_quote", create)
    return captured


@pytest.fixture
def app() -> Iterator[FastAPI]:
    application = FastAPI()
    application.state.limiter = limiter
    application.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    application.include_router(public_quotes.router, prefix="/api")
    application.include_router(brokerage.router, prefix="/api")
    application.dependency_overrides[get_settings] = lambda: SimpleNamespace(
        auth_disabled=False,
        cookie_name="qct_access_token",
    )
    limiter.reset()
    yield application
    limiter.reset()


def _sign_in(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    context = SimpleNamespace(user=SimpleNamespace(id=1, user_type="company", email="laura.aguirre@quick.us"), token="test")
    app.dependency_overrides[dependencies.get_optional_auth_context] = lambda: context
    monkeypatch.setattr(
        dependencies,
        "_effective_features_for_user",
        lambda _user_id: {"full_access": True, "items": []},
    )


def _lane(service: str) -> dict[str, object]:
    body = dict(REQUEST)
    body["service_type"] = service
    if service == "Local":
        body["equipment_type"] = "Van"
        body["rate_type"] = "FTL"
        body["commodity"] = "General Cargo"
        body["destination_state"] = "FL"
        body["destination_city"] = "Orlando"
        body["destination_zip"] = "32801"
    elif service == "Drayage":
        body.update(
            equipment_type="Container 40'",
            commodity=None,
            weight_lb=None,
            origin_country="UNITED STATES",
            origin_location_name="Port of Miami",
            origin_address="1015 North America Way",
            destination_country="UNITED STATES",
            destination_address="100 Harbor Road",
            drayage_port_side="pickup",
        )
    return body


@pytest.mark.parametrize("service", ["FTL", "LTL", "Local", "Drayage"])
def test_visitor_request_stores_server_assigned_values(
    app: FastAPI,
    saved: list[PublicQuoteInput],
    service: str,
) -> None:
    response = TestClient(app).post("/api/public-quotes/requests", json=_lane(service))
    assert response.status_code == 201
    assert response.json() == {"quote_number": "QCT-20261130-00009"}
    assert "valid_until" not in response.json()
    quote = normalize_public_quote(saved[-1], now=saved[-1].issued_at)
    assert quote.client_submitted is True
    assert quote.customer_not_in_catalog is True
    assert quote.client_email == "person@example.com"
    assert quote.preparer_email == "buyer@example.com"
    assert quote.quote_status == "Quoted"
    assert quote.sale_amount is None
    assert quote.cost_amount is None
    assert quote.price_confirmed is None
    assert quote.assigned_bdm is None
    assert quote.service_number is None
    assert quote.email_subject is None
    assert quote.service_type == service


@pytest.mark.parametrize("field", FORBIDDEN)
def test_internal_field_is_rejected_and_nothing_is_stored(
    app: FastAPI,
    saved: list[PublicQuoteInput],
    field: str,
) -> None:
    body = dict(REQUEST)
    body[field] = "Won" if field == "quote_status" else True if field in {"customer_not_in_catalog", "price_confirmed", "client_submitted"} else "secret"
    response = TestClient(app).post("/api/public-quotes/requests", json=body)
    assert response.status_code == 422
    assert saved == []


def test_request_route_is_rate_limited(app: FastAPI, saved: list[PublicQuoteInput]) -> None:
    client = TestClient(app)
    statuses = [client.post("/api/public-quotes/requests", json=REQUEST).status_code for _ in range(21)]
    assert statuses[:20] == [201] * 20
    assert statuses[20] == 429
    assert len(saved) == 20


def test_staff_routes_reject_client_submitted_and_still_save(
    app: FastAPI,
    saved: list[PublicQuoteInput],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sign_in(app, monkeypatch)
    client = TestClient(app)
    rejected = dict(STAFF_QUOTE)
    rejected["client_submitted"] = True
    assert client.post("/api/public-quotes", json=rejected).status_code == 422
    assert client.put("/api/brokerage/freight-quotes/QCT-20261130-00001", json=rejected).status_code == 422
    assert saved == []

    created = client.post("/api/public-quotes", json=STAFF_QUOTE)
    assert created.status_code == 201
    assert normalize_public_quote(saved[-1], now=saved[-1].issued_at).client_submitted is False

    monkeypatch.setattr(
        "api.app.routers.brokerage.update_public_freight_quote",
        lambda number, payload, *, edited_by: SimpleNamespace(
            quote_number=number,
            issued_at=NOW,
            valid_until=NOW,
        ),
    )
    updated = client.put("/api/brokerage/freight-quotes/QCT-20261130-00001", json=STAFF_QUOTE)
    assert updated.status_code == 200
