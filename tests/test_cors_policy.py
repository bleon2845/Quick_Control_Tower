"""QCT-2026-04: CORS must not expose a LAN regex by default."""

from __future__ import annotations

from api.app.config import Settings
from api.app.cors import (
    CORS_ALLOW_HEADERS,
    CORS_ALLOW_METHODS,
    CORS_LAN_DEV_ORIGIN_REGEX,
    cors_middleware_kwargs,
)


def _settings(**overrides: object) -> Settings:
    base = {
        "jwt_secret": "a" * 32,
        "cors_origins": "http://localhost:3000,https://tower.example",
        "cors_lan_dev": False,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def test_cors_production_uses_explicit_origins_only() -> None:
    kwargs = cors_middleware_kwargs(_settings(cors_lan_dev=False))
    assert kwargs["allow_origins"] == ["http://localhost:3000", "https://tower.example"]
    assert "allow_origin_regex" not in kwargs
    assert kwargs["allow_methods"] == CORS_ALLOW_METHODS
    assert kwargs["allow_headers"] == CORS_ALLOW_HEADERS
    assert kwargs["allow_credentials"] is True
    assert "*" not in kwargs["allow_methods"]
    assert "*" not in kwargs["allow_headers"]


def test_cors_lan_dev_enables_regex() -> None:
    kwargs = cors_middleware_kwargs(_settings(cors_lan_dev=True))
    assert kwargs["allow_origin_regex"] == CORS_LAN_DEV_ORIGIN_REGEX
