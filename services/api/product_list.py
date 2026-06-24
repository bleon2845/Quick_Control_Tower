"""
Mintsoft product catalog — ``GET /api/Product/List`` por cliente activo.
"""

from __future__ import annotations

from typing import Any

from services.api.base_api import BaseApiService
from services.config import require_mintsoft_config

PRODUCT_LIST_ENDPOINT = "/api/Product/List"


def _build_params(client_id: int) -> dict[str, Any]:
    return {"ClientId": client_id}


def fetch_products_for_client(
    client_id: int,
    *,
    timeout: int = 120,
) -> list[dict[str, Any]]:
    """Productos de un cliente Mintsoft."""
    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)
    response = api.get(endpoint=PRODUCT_LIST_ENDPOINT, params=_build_params(client_id))

    if response is None:
        return []

    if isinstance(response, list):
        return [row for row in response if isinstance(row, dict)]

    if isinstance(response, dict):
        for key in ("Products", "products", "Items", "items", "Data", "data"):
            raw = response.get(key)
            if isinstance(raw, list):
                return [row for row in raw if isinstance(row, dict)]

    raise TypeError(
        f"Respuesta inesperada de {PRODUCT_LIST_ENDPOINT}: "
        f"se esperaba list, recibió {type(response)}"
    )


def get_product_client_ids_from_db() -> list[int]:
    """``mintsoft_id`` con ``active = 'Y'`` en ``mintsoft_client``."""
    try:
        from services.etl.sync_mintsoft_clients import get_active_client_ids_from_db

        return get_active_client_ids_from_db()
    except Exception:
        return []
