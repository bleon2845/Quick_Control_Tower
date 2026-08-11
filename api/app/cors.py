"""CORS policy helpers (QCT-2026-04)."""

from __future__ import annotations

from typing import Any

from api.app.config import Settings

# Explicit allow-lists — never use "*" with credentialed cookie sessions.
CORS_ALLOW_METHODS = ["GET", "POST", "PATCH", "DELETE"]
CORS_ALLOW_HEADERS = ["Content-Type", "Authorization", "X-Requested-With"]

# Opt-in only via QCT_CORS_LAN_DEV=true (local Next.js Network URL / LAN IP).
CORS_LAN_DEV_ORIGIN_REGEX = (
    r"http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}):\d+"
)


def cors_middleware_kwargs(settings: Settings) -> dict[str, Any]:
    """Build CORSMiddleware kwargs. LAN regex is disabled unless cors_lan_dev is set."""
    kwargs: dict[str, Any] = {
        "allow_origins": settings.cors_origin_list,
        "allow_credentials": True,
        "allow_methods": list(CORS_ALLOW_METHODS),
        "allow_headers": list(CORS_ALLOW_HEADERS),
    }
    if settings.cors_lan_dev:
        kwargs["allow_origin_regex"] = CORS_LAN_DEV_ORIGIN_REGEX
    return kwargs
