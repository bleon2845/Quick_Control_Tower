"""Cache key helpers for finance JSON responses."""

from __future__ import annotations

import hashlib


def filters_hash(**parts: str) -> str:
    raw = "|".join(f"{k}={v}" for k, v in sorted(parts.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def response_cache_key(section: str, params_hash: str, refresh_token: str) -> str:
    return f"finance:{section}:{params_hash}:{refresh_token}"
