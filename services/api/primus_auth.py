"""Login Primus → JWT Bearer (válido ~24h). Cache en memoria del proceso."""

from __future__ import annotations

import threading
import time
from typing import Any

import requests

from services.primus_config import PRIMUS_BASE_URL, PRIMUS_PASSWORD, PRIMUS_USER

_lock = threading.Lock()
_cached_access_token: str | None = None
_cached_expires_at: float = 0.0

_LOGIN_RETRIES = 3
_LOGIN_RETRY_SLEEP_S = 2.0


def _credentials() -> tuple[str, str]:
    user = (PRIMUS_USER or "").strip()
    password = (PRIMUS_PASSWORD or "").strip()
    if not user or not password:
        raise RuntimeError(
            "PRIMUS_USER / PRIMUS_PASSWORD vacíos. "
            "Guarda el `.env` y verifica que no tengan espacios ni comillas rotas."
        )
    return user, password


def _parse_login_payload(data: dict[str, Any]) -> tuple[str, float]:
    """Extrae accessToken y expiry (unix) del body de ``POST /api/v1/login``."""
    inner = data.get("data") if isinstance(data.get("data"), dict) else data
    if not isinstance(inner, dict):
        raise Exception(f"Respuesta login Primus inesperada: {data}")

    token = inner.get("accessToken") or inner.get("access_token") or inner.get("token")
    if not token or not isinstance(token, str):
        raise Exception(f"Error login Primus (sin accessToken): {data}")

    exp_raw = inner.get("exp")
    if exp_raw is not None:
        try:
            expires_at = float(exp_raw)
        except (TypeError, ValueError):
            expires_at = time.time() + 23 * 3600
    else:
        expires_at = time.time() + 23 * 3600

    return token.strip(), expires_at


def _post_login(username: str, password: str) -> requests.Response:
    url = f"{PRIMUS_BASE_URL}/api/v1/login"
    # Dejar que requests setee Content-Type al usar ``json=`` (incluye charset).
    return requests.post(
        url,
        json={"username": username, "password": password},
        headers={"Accept": "application/json"},
        timeout=60,
    )


def _fetch_new_access_token() -> tuple[str, float]:
    username, password = _credentials()
    last_error: Exception | None = None

    for attempt in range(1, _LOGIN_RETRIES + 1):
        response = _post_login(username, password)
        try:
            data = response.json()
        except Exception as exc:
            last_error = Exception(
                f"Login Primus: JSON inválido (HTTP {response.status_code}): "
                f"{response.text[:500]}"
            )
            last_error.__cause__ = exc
            if attempt < _LOGIN_RETRIES:
                print(
                    f"Primus login: respuesta no-JSON HTTP {response.status_code}; "
                    f"reintento {attempt}/{_LOGIN_RETRIES}…"
                )
                time.sleep(_LOGIN_RETRY_SLEEP_S * attempt)
                continue
            raise last_error from exc

        if response.status_code < 400:
            return _parse_login_payload(data)

        # 5xx de Primus a veces es intermitente; reintentar.
        if response.status_code >= 500 and attempt < _LOGIN_RETRIES:
            print(
                f"Primus login: HTTP {response.status_code} "
                f"(intento {attempt}/{_LOGIN_RETRIES}); reintentando…"
            )
            time.sleep(_LOGIN_RETRY_SLEEP_S * attempt)
            last_error = Exception(
                f"Login Primus falló (HTTP {response.status_code}): {data}"
            )
            continue

        raise Exception(
            f"Login Primus falló (HTTP {response.status_code}): {data}"
        )

    if last_error is not None:
        raise last_error
    raise Exception("Login Primus falló sin detalle")


def get_primus_access_token() -> str:
    """Devuelve un JWT válido, reutilizando cache hasta cerca del expiry."""
    global _cached_access_token, _cached_expires_at

    now = time.time()
    with _lock:
        if _cached_access_token and now < _cached_expires_at:
            return _cached_access_token

        token, expires_at = _fetch_new_access_token()
        # Renovar con margen; tokens Primus suelen durar 24h.
        margin = 300.0
        _cached_expires_at = max(now + 60.0, expires_at - margin)
        _cached_access_token = token
        remaining = int(_cached_expires_at - now)
        print(
            f"Primus auth: access token renovado "
            f"(reutilización hasta ~{remaining}s en este proceso)."
        )
        return token


def invalidate_primus_access_token() -> None:
    """Limpia el token en cache (p. ej. tras HTTP 401)."""
    global _cached_access_token, _cached_expires_at
    with _lock:
        _cached_access_token = None
        _cached_expires_at = 0.0


if __name__ == "__main__":
    t = get_primus_access_token()
    print("ACCESS TOKEN (longitud):", len(t))
