"""Cache key helpers for KPI JSON responses."""

from __future__ import annotations

import hashlib


def filters_hash(**parts: str) -> str:
    raw = "|".join(f"{k}={v}" for k, v in sorted(parts.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def response_cache_key(dataset: str, section: str, params_hash: str, refresh_token: str) -> str:
    return f"kpi:{dataset}:{section}:{params_hash}:{refresh_token}"
