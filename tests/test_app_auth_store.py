"""Tests for application auth password hashing."""

from __future__ import annotations

from services.app_auth_store import hash_password, verify_password


def test_hash_password_and_verify_roundtrip() -> None:
    plain = "SecurePass123!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("wrong", hashed)
