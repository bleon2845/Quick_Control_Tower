"""Customer names, BDM names and quote creation need a signed-in company user."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.app import dependencies
from api.app.config import get_settings
from api.app.rate_limit import limiter
from api.app.routers import public_quotes

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)

QUOTE = {
    "issued_at": NOW.isoformat(),
    "client_company_name": "Example Company",
    "client_email": "person@example.com",
    "preparer_email": "preparer@example.com",
    "origin_state": "FL",
    "origin_city": "Miami",
    "origin_zip": "33166",
    "destination_state": "FL",
    "destination_city": "Orlando",
    "destination_zip": "32801",
    "service_type": "Local",
    "equipment_type": "Van",
    "packaging_type": "Pallet",
    "packaging_quantity": 1,
    "quote_status": "Quoted",
}

PROTECTED = [
    ("GET", "/api/public-quotes/customers?q=ex", None),
    ("GET", "/api/public-quotes/bdms", None),
    ("POST", "/api/public-quotes", QUOTE),
]


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace every data function, so no test reaches a database."""
    made: list[str] = []

    def customers(query: str) -> list[dict[str, str]]:
        made.append("customers")
        return [{"name_customer": "Example Company", "assigned_bdm": "Example BDM"}]

    def bdms() -> list[str]:
        made.append("bdms")
        return ["Example BDM"]

    def create(*_args: object, **_kwargs: object) -> SimpleNamespace:
        made.append("create")
        return SimpleNamespace(
            quote_number="QCT-20261130-00001",
            issued_at=NOW,
            valid_until=NOW + timedelta(hours=72),
        )

    def states() -> list[dict[str, str]]:
        made.append("states")
        return [{"code": "FL", "name": "Florida"}]

    monkeypatch.setattr(public_quotes, "search_quote_customers", customers)
    monkeypatch.setattr(public_quotes, "list_commercial_bdms", bdms)
    monkeypatch.setattr(public_quotes, "create_public_freight_quote", create)
    monkeypatch.setattr(public_quotes, "list_enabled_states", states)
    return made


@pytest.fixture
def app() -> Iterator[FastAPI]:
    application = FastAPI()
    application.state.limiter = limiter
    application.include_router(public_quotes.router, prefix="/api")
    application.dependency_overrides[get_settings] = lambda: SimpleNamespace(
        auth_disabled=False,
        cookie_name="qct_access_token",
    )
    limiter.reset()
    yield application
    limiter.reset()


def _sign_in(
    app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
    *,
    user_type: str,
    features: dict[str, object],
) -> None:
    context = SimpleNamespace(user=SimpleNamespace(id=1, user_type=user_type), token="test")
    app.dependency_overrides[dependencies.get_optional_auth_context] = lambda: context
    monkeypatch.setattr(dependencies, "_effective_features_for_user", lambda _user_id: features)


def _page(page_key: str) -> dict[str, object]:
    return {"full_access": False, "items": [{"page_key": page_key, "can_read": True}]}


def _statuses(app: FastAPI) -> list[int]:
    client = TestClient(app)
    return [client.request(method, url, json=body).status_code for method, url, body in PROTECTED]


def test_visitor_is_rejected(app: FastAPI, calls: list[str]) -> None:
    assert _statuses(app) == [401, 401, 401]
    assert calls == []


def test_visitor_is_rejected_before_validation(app: FastAPI, calls: list[str]) -> None:
    client = TestClient(app)
    assert client.get("/api/public-quotes/customers?q=e").status_code == 401
    assert client.post("/api/public-quotes", json={}).status_code == 401
    assert calls == []


def test_client_user_is_rejected(
    app: FastAPI, calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _sign_in(app, monkeypatch, user_type="client", features=_page("brokerage"))
    assert _statuses(app) == [403, 403, 403]
    assert calls == []


def test_company_user_without_transportation_is_rejected(
    app: FastAPI, calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _sign_in(app, monkeypatch, user_type="company", features=_page("finances"))
    assert _statuses(app) == [403, 403, 403]
    assert calls == []


def test_disabled_auth_does_not_open_the_routes(app: FastAPI, calls: list[str]) -> None:
    app.dependency_overrides[get_settings] = lambda: SimpleNamespace(
        auth_disabled=True,
        cookie_name="qct_access_token",
    )
    assert _statuses(app) == [503, 503, 503]
    assert calls == []


@pytest.mark.parametrize("features", [_page("brokerage"), {"full_access": True, "items": []}])
def test_transportation_user_keeps_access(
    app: FastAPI,
    calls: list[str],
    monkeypatch: pytest.MonkeyPatch,
    features: dict[str, object],
) -> None:
    _sign_in(app, monkeypatch, user_type="company", features=features)
    assert _statuses(app) == [200, 200, 201]
    assert calls == ["customers", "bdms", "create"]


def test_location_lookup_stays_public(app: FastAPI, calls: list[str]) -> None:
    response = TestClient(app).get("/api/public-quotes/locations/states")
    assert response.status_code == 200
    assert calls == ["states"]
