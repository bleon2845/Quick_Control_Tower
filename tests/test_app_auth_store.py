"""Tests for application auth password hashing."""

from __future__ import annotations

from services.app_auth_store import (
    INVITE_CODE_TTL_MINUTES,
    LOGIN_CODE_TTL_MINUTES,
    RESET_CODE_TTL_MINUTES,
    hash_password,
    ttl_minutes_for_purpose,
    verify_password,
)


def test_hash_password_and_verify_roundtrip() -> None:
    plain = "SecurePass123!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("wrong", hashed)


def test_ttl_minutes_for_purpose() -> None:
    assert ttl_minutes_for_purpose("login_2fa") == LOGIN_CODE_TTL_MINUTES
    assert ttl_minutes_for_purpose("password_reset") == RESET_CODE_TTL_MINUTES
    assert ttl_minutes_for_purpose("invite") == INVITE_CODE_TTL_MINUTES
    assert INVITE_CODE_TTL_MINUTES == 24 * 60

