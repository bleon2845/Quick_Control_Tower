"""OAuth 2.0 QuickBooks Online (refresh token → access token)."""

from __future__ import annotations

import threading
import time
from typing import Any

import requests

from services.quickbooks_config import QuickbooksCompany, QuickbooksSettings

_lock = threading.Lock()
_cache: dict[str, tuple[str, float]] = {}
_live_refresh: dict[str, str] = {}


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


def _is_invalid_grant(error: BaseException) -> bool:
    text = str(error).lower()
    return "invalid_grant" in text


def _fetch_access_token(
    settings: QuickbooksSettings,
    company: QuickbooksCompany,
    *,
    refresh_token: str,
) -> tuple[str, int, str | None]:
    response = requests.post(
        settings.token_url,
        auth=(settings.client_id, settings.client_secret),
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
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


def _remember_refresh(company: QuickbooksCompany, refresh_token: str) -> None:
    token = (refresh_token or "").strip()
    if not token:
        return
    _live_refresh[company.realm_id] = token
    try:
        from services.quickbooks_token_store import persist_refresh_token

        persist_refresh_token(
            company_key=company.key,
            realm_id=company.realm_id,
            refresh_token=token,
        )
    except Exception as exc:
        print(
            f"QuickBooks OAuth: no se pudo persistir el refresh token de "
            f"{company.entity} ({type(exc).__name__}). "
            "La siguiente corrida puede fallar con invalid_grant."
        )


def _resolve_refresh_token(company: QuickbooksCompany) -> str:
    live = _live_refresh.get(company.realm_id, "").strip()
    if live:
        return live
    try:
        from services.quickbooks_token_store import (
            load_stored_refresh_token,
            seed_refresh_token_if_absent,
        )

        seed_refresh_token_if_absent(company)
        stored = load_stored_refresh_token(company.key)
    except Exception:
        stored = None
    if stored:
        _live_refresh[company.realm_id] = stored
        return stored
    return (company.refresh_token or "").strip()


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

        used_refresh = _resolve_refresh_token(company)
        if not used_refresh:
            raise QuickbooksAuthError(
                f"OAuth QuickBooks: falta refresh token para {company.entity}."
            )
        try:
            token, expires_in, rotated_refresh = _fetch_access_token(
                settings,
                company,
                refresh_token=used_refresh,
            )
        except QuickbooksAuthError as exc:
            bootstrap = (company.env_refresh_token or company.refresh_token or "").strip()
            if _is_invalid_grant(exc) and bootstrap and bootstrap != used_refresh:
                print(
                    f"QuickBooks OAuth: refresh persistido rechazado para "
                    f"{company.entity}; reintento con el token de .env."
                )
                token, expires_in, rotated_refresh = _fetch_access_token(
                    settings,
                    company,
                    refresh_token=bootstrap,
                )
                used_refresh = bootstrap
            else:
                raise
        margin = min(300, max(60, expires_in // 10))
        _cache[company.realm_id] = (token, now + expires_in - margin)
        remaining = int(_cache[company.realm_id][1] - now)
        print(
            f"QuickBooks OAuth: access token renovado para {company.entity} "
            f"(reutilización ~{remaining}s en este proceso)."
        )
        if rotated_refresh and rotated_refresh != used_refresh:
            _remember_refresh(company, rotated_refresh)
            print(
                f"QuickBooks OAuth: refresh token rotado y persistido para "
                f"{company.entity}."
            )
        elif used_refresh:
            _live_refresh[company.realm_id] = used_refresh
        return token
