"""OAuth 2.0 QuickBooks Online (refresh token → access token)."""

from __future__ import annotations

import threading
import time
from typing import Any

import requests

from services.quickbooks_config import QuickbooksCompany, QuickbooksSettings

_lock = threading.Lock()
_cache: dict[str, tuple[str, float]] = {}


class QuickbooksAuthError(RuntimeError):
    """Fallo al renovar el access token de Intuit."""


def invalidate_quickbooks_access_token(realm_id: str) -> None:
    with _lock:
        _cache.pop(realm_id, None)


def _parse_token_payload(data: dict[str, Any]) -> tuple[str, int, str | None]:
    access_token = data.get("access_token")
    if not access_token or not isinstance(access_token, str):
        raise QuickbooksAuthError(f"Error OAuth QuickBooks (sin access_token): {data}")
    expires_in = int(data.get("expires_in") or 3600)
    rotated = data.get("refresh_token")
    new_refresh = rotated.strip() if isinstance(rotated, str) and rotated.strip() else None
    return access_token.strip(), expires_in, new_refresh


def _fetch_access_token(
    settings: QuickbooksSettings,
    company: QuickbooksCompany,
) -> tuple[str, int, str | None]:
    response = requests.post(
        settings.token_url,
        auth=(settings.client_id, settings.client_secret),
        data={
            "grant_type": "refresh_token",
            "refresh_token": company.refresh_token,
        },
        headers={"Accept": "application/json"},
        timeout=60,
    )
    try:
        payload = response.json()
    except Exception as exc:
        raise QuickbooksAuthError(
            f"OAuth QuickBooks: JSON inválido (HTTP {response.status_code}): "
            f"{response.text[:400]}"
        ) from exc
    if response.status_code >= 400:
        raise QuickbooksAuthError(
            f"OAuth QuickBooks falló (HTTP {response.status_code}) "
            f"para {company.entity}: {payload}"
        )
    if not isinstance(payload, dict):
        raise QuickbooksAuthError(f"OAuth QuickBooks: respuesta inesperada: {payload}")
    return _parse_token_payload(payload)


def get_quickbooks_access_token(
    settings: QuickbooksSettings,
    company: QuickbooksCompany,
) -> str:
    """Access token cacheado por realm hasta cerca del expiry."""
    now = time.time()
    with _lock:
        cached = _cache.get(company.realm_id)
        if cached and now < cached[1]:
            return cached[0]

        token, expires_in, rotated_refresh = _fetch_access_token(settings, company)
        margin = min(300, max(60, expires_in // 10))
        _cache[company.realm_id] = (token, now + expires_in - margin)
        remaining = int(_cache[company.realm_id][1] - now)
        print(
            f"QuickBooks OAuth: access token renovado para {company.entity} "
            f"(reutilización ~{remaining}s en este proceso)."
        )
        if rotated_refresh and rotated_refresh != company.refresh_token:
            env_key = (
                "QB_BLUE_JAY_REFRESH_TOKEN"
                if company.key == "blue_jay"
                else "QB_QUICK_LOGISTICS_REFRESH_TOKEN"
            )
            print(
                f"QuickBooks OAuth: Intuit rotó el refresh token de {company.entity}. "
                f"Actualiza {env_key} en `.env`:\n{rotated_refresh}"
            )
        return token
