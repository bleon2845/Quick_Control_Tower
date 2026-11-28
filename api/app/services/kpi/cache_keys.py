"""Cache key helpers for KPI JSON responses."""

from __future__ import annotations

import hashlib

# Sube cuando el JSON de KPI gana campos. Las claves viejas dejan de leerse.
KPI_PAYLOAD_VERSION = "compliance-status-1"


def filters_hash(**parts: str) -> str:
    raw = "|".join(f"{k}={v}" for k, v in sorted(parts.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def response_cache_key(dataset: str, section: str, params_hash: str, refresh_token: str) -> str:
    return f"kpi:{dataset}:{KPI_PAYLOAD_VERSION}:{section}:{params_hash}:{refresh_token}"


def versioned_snapshot_key(snapshot_key: str) -> str:
    return f"{KPI_PAYLOAD_VERSION}:{snapshot_key}"
