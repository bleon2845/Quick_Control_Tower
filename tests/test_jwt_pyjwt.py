"""QCT-2026-11 / QCT-2026-14: PyJWT with algorithm pinning rejects alg=none."""

from __future__ import annotations

import jwt

from api.app.config import Settings
from api.app.services.jwt_service import create_access_token, decode_token


def _settings(**overrides: object) -> Settings:
    data: dict[str, object] = {
        "jwt_secret": "a" * 32,
        "database_url": "",
        "jwt_algorithm": "HS256",
    }
    data.update(overrides)
    return Settings(**data)  # type: ignore[arg-type]


def test_decode_rejects_alg_none() -> None:
    settings = _settings()
    forged = jwt.encode(
        {"sub": "1", "email": "x@y.z", "user_type": "company", "type": "access"},
        key="",
        algorithm="none",
    )
    assert decode_token(settings, forged) is None


def test_decode_rejects_wrong_algorithm_hs384() -> None:
    settings = _settings(jwt_algorithm="HS256")
    token = jwt.encode(
        {"sub": "1", "email": "x@y.z", "user_type": "company", "type": "access"},
        settings.jwt_secret,
        algorithm="HS384",
    )
    assert decode_token(settings, token) is None


def test_roundtrip_access_token() -> None:
    settings = _settings()
    token = create_access_token(
        settings=settings,
        user_id=42,
        email="user@example.com",
        user_type="company",
        client_shortname=None,
    )
    payload = decode_token(settings, token)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["type"] == "access"
