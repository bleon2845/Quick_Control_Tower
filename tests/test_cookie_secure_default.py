"""QCT-2026-08: session cookie Secure defaults to on."""

from __future__ import annotations

from api.app.config import Settings, resolve_cookie_secure, warn_insecure_cookie_if_needed


def test_resolve_cookie_secure_defaults_true() -> None:
    assert resolve_cookie_secure(insecure_dev=None, cookie_secure_raw=None) is True
    assert resolve_cookie_secure(insecure_dev="", cookie_secure_raw="") is True


def test_resolve_cookie_secure_insecure_dev_opt_out() -> None:
    assert resolve_cookie_secure(insecure_dev="true", cookie_secure_raw="true") is False
    assert resolve_cookie_secure(insecure_dev="1", cookie_secure_raw=None) is False


def test_resolve_cookie_secure_explicit_override() -> None:
    assert resolve_cookie_secure(insecure_dev=None, cookie_secure_raw="false") is False
    assert resolve_cookie_secure(insecure_dev=None, cookie_secure_raw="true") is True


def test_warn_insecure_cookie_when_not_debug() -> None:
    settings = Settings(jwt_secret="a" * 32, cookie_secure=False, debug=False)
    assert warn_insecure_cookie_if_needed(settings) is not None


def test_no_warn_when_secure_or_debug() -> None:
    secure = Settings(jwt_secret="a" * 32, cookie_secure=True, debug=False)
    debug = Settings(jwt_secret="a" * 32, cookie_secure=False, debug=True)
    assert warn_insecure_cookie_if_needed(secure) is None
    assert warn_insecure_cookie_if_needed(debug) is None
