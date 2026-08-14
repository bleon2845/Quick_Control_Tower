"""QCT-2026-03: auth endpoints must enforce SlowAPI rate limits."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from api.app.rate_limit import (
    AUTH_FORGOT_PASSWORD_LIMIT,
    AUTH_LOGIN_LIMIT,
    AUTH_RESET_PASSWORD_LIMIT,
    AUTH_SETUP_PASSWORD_LIMIT,
    AUTH_VERIFY_LIMIT,
    client_ip_key,
    limit_auth,
    limiter,
)


def test_auth_rate_limit_constants() -> None:
    assert AUTH_LOGIN_LIMIT == "10/15minutes"
    assert AUTH_VERIFY_LIMIT == "20/15minutes"
    assert AUTH_FORGOT_PASSWORD_LIMIT == "5/hour"
    assert AUTH_RESET_PASSWORD_LIMIT == "10/15minutes"
    assert AUTH_SETUP_PASSWORD_LIMIT == "10/15minutes"


def test_client_ip_key_prefers_forwarded_for() -> None:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "path": "/",
        "raw_path": b"/",
        "root_path": "",
        "scheme": "http",
        "query_string": b"",
        "headers": [(b"x-forwarded-for", b"203.0.113.10, 10.0.0.1")],
        "client": ("127.0.0.1", 12345),
        "server": ("test", 80),
    }
    request = Request(scope)
    assert client_ip_key(request) == "203.0.113.10"


def test_limiter_blocks_after_quota() -> None:
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.get("/limited")
    @limiter.limit("2/minute")
    def limited(request: Request) -> dict[str, str]:
        return {"ok": "1"}

    client = TestClient(app)
    assert client.get("/limited").status_code == 200
    assert client.get("/limited").status_code == 200
    blocked = client.get("/limited")
    assert blocked.status_code == 429


def test_limit_auth_preserves_body_model() -> None:
    """Regression: SlowAPI + future annotations turned body into query (login 422)."""
    from pydantic import BaseModel, EmailStr

    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    class LoginIn(BaseModel):
        email: EmailStr
        password: str

    @app.post("/login")
    @limit_auth("100/minute")
    def login(body: LoginIn, request: Request) -> dict[str, str]:
        return {"email": body.email}

    client = TestClient(app)
    res = client.post("/login", json={"email": "a@b.co", "password": "x"})
    assert res.status_code == 200, res.text
    assert res.json() == {"email": "a@b.co"}
