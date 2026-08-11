"""QCT-2026-01: JWT secret must be set and must not be a known insecure placeholder."""

from __future__ import annotations

import pytest

from api.app.config import require_jwt_secret


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "change-me-in-production",
        "cambiar_secreto_jwt_largo_y_aleatorio",
        "dev-secret",
        "too-short",
    ],
)
def test_require_jwt_secret_rejects_insecure_or_missing(value: str) -> None:
    with pytest.raises(RuntimeError, match="QCT_JWT_SECRET"):
        require_jwt_secret(value)


def test_require_jwt_secret_accepts_strong_secret() -> None:
    secret = "a" * 32
    assert require_jwt_secret(secret) == secret
