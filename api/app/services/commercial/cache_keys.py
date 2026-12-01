"""Cache key helpers for commercial JSON responses."""

from __future__ import annotations

import hashlib

# Sube cuando el JSON de commercial gana campos. Las claves viejas dejan de leerse.
COMMERCIAL_PAYLOAD_VERSION = "pipeline-total-1"


def filters_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def response_cache_key(section: str, params_hash: str, refresh_token: str) -> str:
    return f"commercial:{COMMERCIAL_PAYLOAD_VERSION}:{section}:{params_hash}:{refresh_token}"
