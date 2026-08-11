"""JWT helpers for access and pending-2FA tokens (PyJWT; QCT-2026-11)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from api.app.config import Settings


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(
    *,
    settings: Settings,
    user_id: int,
    email: str,
    user_type: str,
    client_shortname: str | None,
) -> str:
    expire = _utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "email": email,
        "user_type": user_type,
        "client_shortname": client_shortname,
        "type": "access",
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_pending_token(
    *,
    settings: Settings,
    user_id: int,
    email: str,
    purpose: str,
) -> str:
    expire = _utcnow() + timedelta(minutes=settings.pending_2fa_expire_minutes)
    payload = {
        "sub": str(user_id),
        "email": email,
        "purpose": purpose,
        "type": "pending",
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(settings: Settings, token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError:
        return None
