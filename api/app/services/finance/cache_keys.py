"""Cache key helpers for finance JSON responses."""

from __future__ import annotations

import hashlib

# Sube cuando el JSON de finanzas gana campos o cambia una fórmula.
FINANCE_PAYLOAD_VERSION = "budget-compliance-2"
# Si aún no hay filas de la versión nueva, el stream sirve estas claves para no dejar la pantalla vacía.
FINANCE_PAYLOAD_FALLBACK_VERSIONS: tuple[str, ...] = ("budget-compliance-1",)


def filters_hash(**parts: str) -> str:
    raw = "|".join(f"{k}={v}" for k, v in sorted(parts.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def response_cache_key(section: str, params_hash: str, refresh_token: str) -> str:
    return f"finance:{FINANCE_PAYLOAD_VERSION}:{section}:{params_hash}:{refresh_token}"
