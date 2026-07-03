"""Cache key helpers for commercial JSON responses."""

from __future__ import annotations

import hashlib


def filters_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def response_cache_key(section: str, params_hash: str, refresh_token: str) -> str:
    return f"commercial:{section}:{params_hash}:{refresh_token}"
