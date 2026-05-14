import threading
import time

import requests

from services.bigin_config import (
    BIGIN_CLIENT_ID,
    BIGIN_CLIENT_SECRET,
    BIGIN_REFRESH_TOKEN,
)

_lock = threading.Lock()
_cached_access_token: str | None = None
_cached_expires_at: float = 0.0


def _fetch_new_access_token() -> tuple[str, int]:
    url = "https://accounts.zoho.com/oauth/v2/token"

    params = {
        "refresh_token": BIGIN_REFRESH_TOKEN,
        "client_id": BIGIN_CLIENT_ID,
        "client_secret": BIGIN_CLIENT_SECRET,
        "grant_type": "refresh_token",
    }

    response = requests.post(url, params=params, timeout=60)
    data = response.json()

    if "access_token" not in data:
        raise Exception(f"Error OAuth Bigin: {data}")

    expires_in = int(data.get("expires_in", 3600))
    return data["access_token"], expires_in


def get_bigin_access_token() -> str:
    """Return a valid access token, reusing the in-memory cache until near expiry.

    Zoho throttles the refresh-token endpoint if called on every API request; the
    activities sync issues many HTTP calls, so we must not POST to /oauth/v2/token
    more than roughly once per hour per process.
    """
    global _cached_access_token, _cached_expires_at

    now = time.time()
    with _lock:
        if _cached_access_token and now < _cached_expires_at:
            return _cached_access_token

        token, expires_in = _fetch_new_access_token()
        # Renew a bit before real expiry to avoid edge-of-window 401s
        margin = min(300, max(60, expires_in // 10))
        _cached_expires_at = now + expires_in - margin
        _cached_access_token = token
        print(
            f"Bigin OAuth: access token renovado (válido ~{expires_in}s, "
            f"reutilización hasta ~{int(_cached_expires_at - now)}s en este proceso)."
        )
        return token


def invalidate_bigin_access_token() -> None:
    """Clear cached token (e.g. after 401 from Bigin API)."""
    global _cached_access_token, _cached_expires_at
    with _lock:
        _cached_access_token = None
        _cached_expires_at = 0.0


if __name__ == "__main__":

    token = get_bigin_access_token()

    print("\nACCESS TOKEN (longitud):", len(token))